import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def send_password_reset_email(email, reset_url):
    config = current_app.config

    if config.get("MAIL_SUPPRESS_SEND"):
        return

    server = config.get("MAIL_SERVER")
    sender = config.get("MAIL_DEFAULT_SENDER")

    if not server or not sender:
        raise RuntimeError("Password reset email is not configured")

    message = EmailMessage()
    message["Subject"] = "Reset your LiveBid password"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        "We received a request to reset your LiveBid password.\n\n"
        f"Use this link within 30 minutes:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )

    port = config.get("MAIL_PORT", 587)
    timeout = config.get("MAIL_TIMEOUT", 10)

    with smtplib.SMTP(server, port, timeout=timeout) as smtp:
        if config.get("MAIL_USE_TLS", True):
            smtp.starttls(context=ssl.create_default_context())

        username = config.get("MAIL_USERNAME")
        password = config.get("MAIL_PASSWORD")

        if username and password:
            smtp.login(username, password)

        smtp.send_message(message)

def send_verification_email(email, verification_url):
    config = current_app.config

    if config.get("MAIL_SUPPRESS_SEND"):
        return

    server = config.get("MAIL_SERVER")
    sender = config.get("MAIL_DEFAULT_SENDER")

    if not server or not sender:
        raise RuntimeError("Verification email is not configured")

    message = EmailMessage()
    message["Subject"] = "Verify your LiveBid email"
    message["From"] = sender
    message["To"] = email

    message.set_content(
        "Welcome to LiveBid!\n\n"
        "Please verify your email address using this link:\n\n"
        f"{verification_url}\n\n"
        "This link expires in 24 hours and can only be used once.\n\n"
        "If you did not create this account, ignore this email."
    )

    port = config.get("MAIL_PORT", 587)
    timeout = config.get("MAIL_TIMEOUT", 10)

    with smtplib.SMTP(server, port, timeout=timeout) as smtp:
        if config.get("MAIL_USE_TLS", True):
            smtp.starttls(context=ssl.create_default_context())

        username = config.get("MAIL_USERNAME")
        password = config.get("MAIL_PASSWORD")

        if username and password:
            smtp.login(username, password)

        smtp.send_message(message)