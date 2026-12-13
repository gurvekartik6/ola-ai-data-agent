"""Send short-lived password recovery tokens over authenticated SMTP."""
from email.message import EmailMessage
import smtplib
import ssl
from config.settings import get_settings

def configured():
    s = get_settings()
    return bool(s.smtp_host and s.smtp_user and s.smtp_password and s.smtp_from)

def send_reset(email: str, token: str):
    s = get_settings()
    msg = EmailMessage()
    msg["Subject"] = "DataHelm AI password reset"
    msg["From"] = s.smtp_from
    msg["To"] = email
    msg.set_content("Enter this one-time code on the DataHelm AI Reset password page. "
                    "It expires in 15 minutes. If you did not request it, ignore this email.\n\n" + token)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as client:
        client.ehlo()
        client.starttls(context=ssl.create_default_context())
        client.ehlo()
        client.login(s.smtp_user, s.smtp_password.get_secret_value())
        client.send_message(msg)
