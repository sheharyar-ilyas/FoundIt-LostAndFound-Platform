import json
import urllib.request
from app.mailer import send_verification_email


def test_brevo_mode_posts_to_api(app, monkeypatch):
    sent = {}

    class Dummy:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(request, timeout=0):
        sent["url"] = request.full_url
        sent["body"] = json.loads(request.data)
        sent["key"] = request.get_header("Api-key")
        return Dummy()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    app.config.update(MAIL_MODE="brevo", BREVO_API_KEY="xkeysib-test", MAIL_FROM="FindIt <me@gmail.com>")

    class U: name = "Sam"; email = "sam@student.test.edu"

    send_verification_email(U, "https://x/verify/abc")
    assert sent["url"] == "https://api.brevo.com/v3/smtp/email"
    assert sent["key"] == "xkeysib-test"
    assert sent["body"]["sender"] == {"name": "FindIt", "email": "me@gmail.com"}
    assert sent["body"]["to"][0]["email"] == "sam@student.test.edu"
