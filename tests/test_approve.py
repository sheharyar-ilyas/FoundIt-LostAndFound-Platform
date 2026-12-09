from app import _approve_registered_accounts
from app.extensions import db
from app.models import User


def test_approve_verifies_and_promotes(app, monkeypatch):
    for email in ("a@student.test.edu", "b@student.test.edu"):
        user = User(name="Test User", email=email)
        user.set_password("Password123")
        db.session.add(user)
    db.session.commit()
    monkeypatch.setenv("VERIFY_EMAILS", "a@student.test.edu, missing@student.test.edu")
    monkeypatch.setenv("PROMOTE_ADMIN_EMAILS", "b@student.test.edu")
    _approve_registered_accounts(app)
    a = db.session.query(User).filter_by(email="a@student.test.edu").one()
    b = db.session.query(User).filter_by(email="b@student.test.edu").one()
    assert a.is_verified and not a.is_admin
    assert b.is_verified and b.is_admin
