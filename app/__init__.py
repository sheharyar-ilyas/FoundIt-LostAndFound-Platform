from datetime import date
from pathlib import Path
import click
from flask import Flask, render_template
from flask_login import current_user
from .config import Config
from .extensions import db, login_manager
from .security import check_csrf, csrf_token


def _bootstrap_accounts(app):
    """Create the first admin / a test student from ADMIN_* and STUDENT_* settings (no terminal needed).

    Remove the ADMIN_PASSWORD and STUDENT_PASSWORD settings once the accounts exist.
    """
    import os
    from .models import User
    from .security import allowed_student_email, clean_text

    for prefix, is_admin in (("ADMIN", True), ("STUDENT", False)):
        email = os.getenv(f"{prefix}_EMAIL", "").strip().lower()
        password = os.getenv(f"{prefix}_PASSWORD", "")
        name = clean_text(os.getenv(f"{prefix}_NAME", "FindIt Admin" if is_admin else "Test Student"), 90, 2)
        if not email or not password:
            continue
        try:
            if "@" not in email or not name or len(password) < 8:
                app.logger.warning("%s_* account skipped: needs a valid email, name and 8+ character password", prefix)
            elif not is_admin and not allowed_student_email(email):
                app.logger.warning("%s_EMAIL is not on an allowed student domain; skipped", prefix)
            elif db.session.query(User).filter_by(email=email).first() is None:
                user = User(name=name, email=email, is_verified=True, is_admin=is_admin)
                user.set_password(password)
                db.session.add(user)
                db.session.commit()
                app.logger.warning("Created %s account: %s", "admin" if is_admin else "student", email)
        except Exception:
            db.session.rollback()
            app.logger.exception("Could not create the %s account", prefix)


def _approve_registered_accounts(app):
    """Verify (VERIFY_EMAILS) or promote to admin (PROMOTE_ADMIN_EMAILS) accounts that registered on the site.

    Both settings are comma-separated email lists. Only whoever controls the host settings can use them.
    """
    import os
    from .models import User

    def emails(name):
        return [e.strip().lower() for e in os.getenv(name, "").split(",") if e.strip()]

    for email in emails("VERIFY_EMAILS") + emails("PROMOTE_ADMIN_EMAILS"):
        try:
            user = db.session.query(User).filter_by(email=email).first()
            if user is None:
                app.logger.warning("Approve skipped: no registered account for %s (register on the site first)", email)
                continue
            user.is_verified = True
            if email in emails("PROMOTE_ADMIN_EMAILS"):
                user.is_admin = True
            db.session.commit()
            app.logger.warning("Approved account: %s%s", email, " (admin)" if user.is_admin else "")
        except Exception:
            db.session.rollback()
            app.logger.exception("Could not approve %s", email)


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY must not be empty")
    if not app.testing and not app.debug and app.config["SECRET_KEY"] == "dev-key-change-before-deploying":
        raise RuntimeError("Set a strong SECRET_KEY in .env before running in production")
    if not app.testing and not app.debug and app.config["MAIL_MODE"] == "console":
        raise RuntimeError("MAIL_MODE=console is for local development only. Configure Brevo, SMTP or Resend.")
    if app.config["TRUST_PROXY"]:
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    if app.config["UPLOAD_STORAGE"] not in {"local", "database"}:
        raise RuntimeError("UPLOAD_STORAGE must be local or database")
    if app.config["UPLOAD_STORAGE"] == "local":
        Path(app.config["UPLOAD_ROOT"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id)) if str(user_id).isdigit() else None

    app.before_request(check_csrf)

    @app.context_processor
    def inject_layout():
        unread = 0
        if current_user.is_authenticated:
            from .models import Notification
            unread = db.session.query(Notification).filter_by(user_id=current_user.id, is_read=False).count()
        return {"csrf_token": csrf_token, "unread_notifications": unread, "today": date.today().isoformat()}

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'"
        return response

    from .auth import bp as auth_bp
    from .reports import bp as reports_bp
    from .claims import bp as claims_bp
    from .admin import bp as admin_bp
    from .messages import bp as messages_bp
    from .notifications import bp as notifications_bp
    for bp in (auth_bp, reports_bp, claims_bp, admin_bp, messages_bp, notifications_bp):
        app.register_blueprint(bp)

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def handled_error(error):
        code = error.code
        return render_template("errors/error.html", code=code, detail=error.description), code

    @app.cli.command("init-db")
    def init_db():
        """Create tables in the configured database (first-time local setup)."""
        db.create_all()
        click.echo("FindIt database tables created.")

    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_admin(name, email, password):
        """Bootstrap an administrator via a trusted local terminal."""
        from .security import clean_text
        email = email.strip().lower()
        if "@" not in email or not clean_text(name, 90) or len(password) < 8:
            raise click.BadParameter("Enter a name, valid email and password of 8+ characters")
        if db.session.query(User).filter_by(email=email).first():
            raise click.ClickException("An account with that email already exists")
        user = User(name=name.strip(), email=email, is_verified=True, is_admin=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Created administrator account: {email}")

    @app.cli.command("create-student")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_student(name, email, password):
        """Create an already-verified student account (use when email delivery is not available)."""
        from .security import allowed_student_email, clean_text
        email = email.strip().lower()
        if not allowed_student_email(email):
            raise click.ClickException("Email is not on an allowed student domain (ALLOWED_STUDENT_EMAIL_DOMAINS)")
        if not clean_text(name, 90, 2) or len(password) < 8 or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
            raise click.BadParameter("Enter a name, and a password of 8+ characters with a letter and a number")
        if db.session.query(User).filter_by(email=email).first():
            raise click.ClickException("An account with that email already exists")
        user = User(name=name.strip(), email=email, is_verified=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Created verified student account: {email}")

    @app.cli.command("send-test-email")
    @click.option("--to", prompt=True, help="Address that should receive the test email")
    def send_test_email(to):
        """Send a test verification email to check the mail settings."""
        from .mailer import send_verification_email

        class Recipient:
            name = "Test"
            email = to

        try:
            send_verification_email(Recipient, "https://example.com/this-is-a-test-link")
        except Exception as error:
            raise click.ClickException(f"Email failed: {error}")
        click.echo(f"Mail mode '{app.config['MAIL_MODE']}' accepted the test email for {to}. Check the inbox and spam folder.")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Add demo students and sample reports so the screens can be checked quickly."""
        from datetime import timedelta
        from .models import Report, StatusHistory
        domain = app.config["ALLOWED_STUDENT_EMAIL_DOMAINS"][0]
        people = {}
        for name, local in (("Ayesha Khan", "ayesha"), ("Bilal Ahmed", "bilal")):
            email = f"{local}@{domain}"
            user = db.session.query(User).filter_by(email=email).first()
            if user is None:
                user = User(name=name, email=email, is_verified=True)
                user.set_password("Password123")
                db.session.add(user)
                db.session.flush()
            people[local] = user
        today = date.today()
        samples = (
            ("lost", "Black leather wallet", "ID & Cards", "Brown stitched edges with a student card inside.", "Main Library", "ayesha", 3),
            ("found", "Black wallet", "ID & Cards", "Found near the library stairs. Contains a student card.", "Main Library", "bilal", 2),
            ("found", "Blue water bottle", "Other", "Steel bottle covered in stickers.", "Cafeteria", "bilal", 1),
            ("lost", "White earbuds case", "Electronics", "Scratched lid, small black strap attached.", "CS Department", "bilal", 4),
        )
        for kind, title, category, description, location, owner, days_ago in samples:
            if db.session.query(Report).filter_by(title=title, kind=kind).first():
                continue
            report = Report(author_id=people[owner].id, kind=kind, title=title, category=category,
                            description=description, location=location, item_date=today - timedelta(days=days_ago))
            db.session.add(report)
            db.session.flush()
            db.session.add(StatusHistory(report_id=report.id, actor_id=people[owner].id,
                                         new_status="open", note="Report created"))
        db.session.commit()
        click.echo(f"Demo data ready. Log in with ayesha@{domain} or bilal@{domain}, password: Password123")

    app.logger.warning("FindIt started. Mail mode: %s | debug: %s", app.config["MAIL_MODE"], app.debug)

    if app.config["AUTO_CREATE_TABLES"]:
        with app.app_context():
            try:
                db.create_all()
            except Exception:
                app.logger.exception("Could not create database tables")
                raise
            else:
                _bootstrap_accounts(app)
                _approve_registered_accounts(app)

    return app


_default_app = None


def __getattr__(name):
    """Lets `gunicorn app:app` (a common host default) find the application."""
    global _default_app
    if name == "app":
        if _default_app is None:
            _default_app = create_app()
        return _default_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
