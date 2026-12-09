import json
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr
from flask import current_app


def _body(user, link):
    return (
        f"Hello {user.name},\n\n"
        f"Verify your student email to use FindIt:\n{link}\n\n"
        "This link expires in 24 hours.\n"
    )


def _send_with_resend(config, user, link):
    """Send through Resend's HTTPS API (works on hosts that block SMTP ports)."""
    if not config["RESEND_API_KEY"]:
        raise RuntimeError("RESEND_API_KEY is required when MAIL_MODE=resend")
    payload = json.dumps({
        "from": config["MAIL_FROM"],
        "to": [user.email],
        "subject": "Verify your FindIt student email",
        "text": _body(user, link),
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {config['RESEND_API_KEY']}",
            "Content-Type": "application/json",
            "User-Agent": "FindIt/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15):
            pass
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"Resend rejected the email ({error.code}): {detail}") from error


def _send_with_brevo(config, user, link):
    """Send through Brevo's HTTPS API. The sender (MAIL_FROM) must be verified in Brevo."""
    if not config["BREVO_API_KEY"]:
        raise RuntimeError("BREVO_API_KEY is required when MAIL_MODE=brevo")
    sender_name, sender_email = parseaddr(config["MAIL_FROM"])
    payload = json.dumps({
        "sender": {"name": sender_name or config["MAIL_FROM_NAME"], "email": sender_email},
        "to": [{"email": user.email, "name": user.name}],
        "subject": "Verify your FindIt student email",
        "textContent": _body(user, link),
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=payload,
        method="POST",
        headers={
            "api-key": config["BREVO_API_KEY"],
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "FindIt/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15):
            pass
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"Brevo rejected the email ({error.code}): {detail}") from error


def send_verification_email(user, link):
    config = current_app.config
    mode = config["MAIL_MODE"]
    if mode == "console":
        current_app.logger.warning("DEVELOPMENT ONLY verification for %s: %s", user.email, link)
        return
    if mode == "resend":
        _send_with_resend(config, user, link)
        current_app.logger.warning("Verification email accepted by Resend for %s", user.email)
        return
    if mode == "brevo":
        _send_with_brevo(config, user, link)
        current_app.logger.warning("Verification email accepted by Brevo for %s", user.email)
        return
    if mode != "smtp":
        raise RuntimeError("MAIL_MODE must be smtp, brevo, resend or console")
    if not config["SMTP_HOST"]:
        raise RuntimeError("SMTP_HOST is required for SMTP email verification")
    message = EmailMessage()
    message["Subject"] = "Verify your FindIt student email"
    message["From"] = config["MAIL_FROM"]
    message["To"] = user.email
    message.set_content(_body(user, link))
    with smtplib.SMTP(config["SMTP_HOST"], config["SMTP_PORT"], timeout=15) as smtp:
        if config["SMTP_USE_TLS"]:
            smtp.starttls()
        if config["SMTP_USER"]:
            smtp.login(config["SMTP_USER"], config["SMTP_PASSWORD"])
        smtp.send_message(message)
