from datetime import timedelta
import hashlib
import secrets
from flask import Blueprint, flash, redirect, render_template, request, url_for, current_app
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError
from .extensions import db
from .models import User, VerificationToken, utcnow
from .security import allowed_student_email, clean_text, safe_next
from .mailer import send_verification_email

bp = Blueprint("auth", __name__, url_prefix="/auth")


def issue_token(user):
    raw = secrets.token_urlsafe(40)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    db.session.add(VerificationToken(user_id=user.id, token_hash=digest, expires_at=utcnow() + timedelta(hours=24)))
    db.session.commit()
    link = url_for("auth.verify", token=raw, _external=True)
    send_verification_email(user, link)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated and current_user.is_verified:
        return redirect(url_for("reports.mine"))
    if request.method == "POST":
        name = clean_text(request.form.get("name"), 90, 2)
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        if not name:
            flash("Enter a name between 2 and 90 characters.", "error")
        elif not allowed_student_email(email):
            flash("Use your university student email address. Ask the administrator to configure the accepted domain.", "error")
        elif len(password) < 8 or len(password) > 128 or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
            flash("Use a password of 8–128 characters with at least one letter and one number.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif db.session.query(User).filter_by(email=email).first():
            flash("An account already exists with that email.", "error")
        else:
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("An account already exists with that email.", "error")
            else:
                login_user(user)
                try:
                    issue_token(user)
                except Exception:
                    current_app.logger.exception("Unable to deliver verification email")
                    flash("Account created, but verification delivery failed. Please retry after email is configured.", "warning")
                else:
                    flash("Account created. Follow the verification link sent to your student email.", "success")
                return redirect(url_for("auth.verify_notice"))
    return render_template("auth/register.html", allowed_domains=current_app.config["ALLOWED_STUDENT_EMAIL_DOMAINS"])


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated and current_user.is_verified:
        return redirect(url_for("reports.mine"))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = db.session.query(User).filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            if not user.is_verified:
                flash("You must verify your student email to continue.", "warning")
                return redirect(url_for("auth.verify_notice"))
            flash("Welcome back!", "success")
            return redirect(safe_next(request.form.get("next")) or url_for("reports.mine"))
        flash("Incorrect email or password.", "error")
    return render_template("auth/login.html", next=safe_next(request.args.get("next", "")))


@bp.route("/verify/<token>")
def verify(token):
    digest = hashlib.sha256(token.encode()).hexdigest()
    row = db.session.query(VerificationToken).filter_by(token_hash=digest, used_at=None).first()
    if row is None or row.expires_at < utcnow():
        flash("Verification link is invalid or expired. Request a new link.", "error")
        return redirect(url_for("auth.login"))
    row.used_at = utcnow()
    row.user.is_verified = True
    db.session.commit()
    login_user(row.user)
    flash("Your student email is verified. Welcome to FindIt!", "success")
    return redirect(url_for("reports.mine"))


@bp.route("/verify-notice")
@login_required
def verify_notice():
    if current_user.is_verified:
        return redirect(url_for("reports.mine"))
    return render_template("auth/verify_notice.html")


@bp.post("/resend-verification")
@login_required
def resend_verification():
    if current_user.is_verified:
        return redirect(url_for("reports.mine"))
    # One new email per minute, so the free email quota cannot be drained.
    latest = db.session.query(VerificationToken).filter_by(user_id=current_user.id).order_by(VerificationToken.id.desc()).first()
    if latest is not None and latest.expires_at - timedelta(hours=24) > utcnow() - timedelta(seconds=60):
        flash("A verification email was sent a moment ago. Please wait one minute and check your inbox and spam folder.", "warning")
        return redirect(url_for("auth.verify_notice"))
    # Expire previous links before issuing a new one.
    db.session.query(VerificationToken).filter_by(user_id=current_user.id, used_at=None).update({"used_at": utcnow()})
    db.session.commit()
    try:
        issue_token(current_user)
        flash("A new verification link has been sent.", "success")
    except Exception:
        current_app.logger.exception("Verification mail failed")
        flash("Unable to send verification email. Check mail configuration.", "error")
    return redirect(url_for("auth.verify_notice"))


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have signed out.", "info")
    return redirect(url_for("reports.home"))
