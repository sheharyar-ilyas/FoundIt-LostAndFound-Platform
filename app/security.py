import hmac
import re
import secrets
from functools import wraps
from flask import abort, current_app, flash, redirect, request, session, url_for
from flask_login import current_user

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def allowed_student_email(email):
    email = email.strip().lower()
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        return False
    domain = email.rpartition("@")[2]
    return domain in current_app.config["ALLOWED_STUDENT_EMAIL_DOMAINS"]


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def check_csrf():
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("csrf_token", "")
        received = request.form.get("csrf_token", "") or request.headers.get("X-CSRF-Token", "")
        if not expected or not hmac.compare_digest(expected.encode("utf-8"), received.encode("utf-8")):
            abort(400, "Invalid or missing CSRF token. Refresh the form and try again.")


def verified_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.full_path))
        if not current_user.is_verified:
            flash("Verify your university student email to access this feature.", "warning")
            return redirect(url_for("auth.verify_notice"))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_verified or not current_user.is_admin:
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


def safe_next(target):
    # Prevent open redirects: only accept local relative paths.
    return target if target and target.startswith("/") and not target.startswith("//") and "\\" not in target and not any(ord(c) < 32 or ord(c) == 127 for c in target) else None


def clean_text(value, maximum=200, minimum=1):
    value = " ".join((value or "").split())
    return value if minimum <= len(value) <= maximum else None
