from app.extensions import db
from app.models import User


def test_resend_has_one_minute_cooldown(app, client):
    user = User(name="Sam Lee", email="sam@student.test.edu")
    user.set_password("Password123")
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as s:
        s["csrf_token"] = "tok"
    client.post("/auth/login", data={"csrf_token": "tok", "email": "sam@student.test.edu", "password": "Password123"})
    first = client.post("/auth/resend-verification", data={"csrf_token": "tok"}, follow_redirects=True)
    assert "new verification link has been sent" in first.get_data(as_text=True)
    second = client.post("/auth/resend-verification", data={"csrf_token": "tok"}, follow_redirects=True)
    assert "wait one minute" in second.get_data(as_text=True)
