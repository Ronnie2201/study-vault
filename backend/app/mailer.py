import smtplib
import ssl
from email.message import EmailMessage

from .config import settings


def send_password_reset_email(recipient: str, reset_url: str) -> None:
    if not all(
        (
            settings.smtp_host,
            settings.smtp_username,
            settings.smtp_password,
            settings.smtp_from_email,
        )
    ):
        raise RuntimeError("SMTP password reset settings are incomplete")

    message = EmailMessage()
    message["Subject"] = "Reset your StudyVault password"
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(
        "We received a request to reset your StudyVault password.\n\n"
        f"Use this link within "
        f"{settings.password_reset_token_expire_minutes} minutes:\n"
        f"{reset_url}\n\n"
        "If you did not request a password reset, you can ignore this email."
    )

    context = ssl.create_default_context()
    with smtplib.SMTP(
        settings.smtp_host,
        settings.smtp_port,
        timeout=10,
    ) as smtp:
        smtp.ehlo()
        smtp.starttls(context=context)
        smtp.ehlo()
        smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
