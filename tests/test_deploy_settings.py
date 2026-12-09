import json
from app.config import database_url


def test_database_url_variants(monkeypatch):
    for name in ("DATABASE_URL", "MYSQL_HOST", "MYSQL_PORT", "MYSQL_DATABASE", "MYSQL_USER", "MYSQL_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATABASE_URL", "mysql://u:p@db.example.com:3306/app")
    assert database_url() == "mysql+pymysql://u:p@db.example.com:3306/app?charset=utf8mb4"
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.setenv("MYSQL_HOST", "ramnaym-mysql")
    monkeypatch.setenv("MYSQL_DATABASE", "project_db")
    monkeypatch.setenv("MYSQL_USER", "project_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "p@ss:word/1")
    assert database_url() == "mysql+pymysql://project_user:p%40ss%3Aword%2F1@ramnaym-mysql:3306/project_db?charset=utf8mb4"


def test_resend_mode_sends_https_request(app, monkeypatch):
    import urllib.request
    from app.mailer import send_verification_email
    sent = {}

    class Dummy:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(request, timeout=0):
        sent["url"] = request.full_url
        sent["body"] = json.loads(request.data)
        sent["auth"] = request.get_header("Authorization")
        return Dummy()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    app.config.update(MAIL_MODE="resend", RESEND_API_KEY="re_test", MAIL_FROM="no-reply@example.com")

    class U: name = "Sam"; email = "sam@student.test.edu"

    send_verification_email(U, "https://x/verify/abc")
    assert sent["url"] == "https://api.resend.com/emails"
    assert sent["auth"] == "Bearer re_test"
    assert sent["body"]["to"] == ["sam@student.test.edu"]
    assert "https://x/verify/abc" in sent["body"]["text"]
