"""Sending email.

Real delivery needs an SMTP server (MAIL_SERVER, MAIL_PORT, MAIL_USERNAME, MAIL_PASSWORD,
MAIL_FROM, MAIL_USE_TLS). Without MAIL_SERVER nothing is sent: messages are logged and kept
in app.extensions["outbox"], which is how development and the tests see them.
"""

import smtplib
from email.message import EmailMessage

from flask import current_app


class MailError(Exception):
    pass


def send_mail(to, subject, body):
    config = current_app.config
    message = EmailMessage()
    message["To"] = to
    message["From"] = config.get("MAIL_FROM", "exam@localhost")
    message["Subject"] = subject
    message.set_content(body)

    server = config.get("MAIL_SERVER")
    if not server:
        if config.get("MAIL_FAIL"):  # lets tests simulate an outage
            raise MailError("Mail delivery is not available.")
        current_app.extensions["outbox"].append(message)
        current_app.logger.info("MAIL (not sent, no MAIL_SERVER)\nTo: %s\nSubject: %s\n\n%s", to, subject, body)
        return

    try:
        with smtplib.SMTP(server, config.get("MAIL_PORT", 25), timeout=10) as smtp:
            if config.get("MAIL_USE_TLS"):
                smtp.starttls()
            if config.get("MAIL_USERNAME"):
                smtp.login(config["MAIL_USERNAME"], config.get("MAIL_PASSWORD", ""))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        current_app.logger.error("Sending mail to %s failed: %s", to, exc)
        raise MailError(str(exc)) from exc
