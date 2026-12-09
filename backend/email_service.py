import logging
import os
import smtplib
from email.message import EmailMessage


logger = logging.getLogger(__name__)


def _smtp_settings() -> tuple[str, str, str, str, int] | None:

    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        logger.exception("Could not load the environment file")

    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip()
    sender = os.getenv("SMTP_FROM", user).strip()
    port = int(os.getenv("SMTP_PORT", "587"))

    if not host or not user or not password or not sender:
        return None

    return host, user, password, sender, port


def _send_email(address: str, subject: str, body: str) -> bool:

    if "@" not in address:
        return False

    settings = _smtp_settings()

    if settings is None:
        logger.info(
            "Email was not sent because SMTP is not configured."
        )
        return False

    host, user, password, sender, port = settings

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = address
    message.set_content(body)

    try:

        with smtplib.SMTP(host, port, timeout=20) as smtp:
            smtp.starttls()
            smtp.login(user, password)
            smtp.send_message(message)

        return True

    except Exception:

        logger.exception("Could not send the email")
        return False


def send_account_created_email(address: str) -> bool:
    """
    Email the new user that their IntelliBot
    account was created.
    """

    return _send_email(
        address,
        "You created an IntelliBot account",
        "You have successfully created an "
        "IntelliBot account.\n\n"
        f"Sign in with {address} to start chatting.\n"
    )


def send_login_email(address: str) -> bool:
    """
    Email the user that they signed in successfully.
    """

    return _send_email(
        address,
        "You logged in to IntelliBot",
        "You have successfully logged in "
        f"to IntelliBot as {address}.\n\n"
        "If this was not you, change your password.\n"
    )
