from app import _bootstrap_accounts
from app.extensions import db
from app.models import User


def test_bootstrap_creates_admin_and_student_once(app, monkeypatch):
    app.config["PASSWORD_HASH_METHOD"] = "pbkdf2:sha256:1000"
    monkeypatch.setenv("ADMIN_EMAIL", "boss@student.test.edu")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongPass1")
    monkeypatch.setenv("STUDENT_EMAIL", "kid@student.test.edu")
    monkeypatch.setenv("STUDENT_PASSWORD", "StrongPass2")
    _bootstrap_accounts(app)
    _bootstrap_accounts(app)
    admin = db.session.query(User).filter_by(email="boss@student.test.edu").one()
    student = db.session.query(User).filter_by(email="kid@student.test.edu").one()
    assert admin.is_admin and admin.is_verified and not student.is_admin and student.is_verified
    assert admin.password_hash.startswith("pbkdf2:sha256")
    assert admin.check_password("StrongPass1")
