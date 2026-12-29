"""Sending email.

  ConsoleEmail   logs the email instead of sending it (development, tests). The default.
  BrevoEmail     Brevo's HTTP API (free: 300 emails a day). Render's free plan blocks the SMTP
                 ports, so an HTTP API is the way to send from there.

Every email carries an unsubscribe link and a List-Unsubscribe header (Canada's anti-spam law, CASL,
requires a working way to opt out).
"""
import logging
from dataclasses import dataclass
from typing import Protocol

import requests

log = logging.getLogger("uvicorn.error")


@dataclass
class Email:
    to: str
    subject: str
    text: str
    html: str
    unsubscribe_url: str


class EmailSender(Protocol):
    def send(self, email: Email) -> None: ...


class ConsoleEmail:
    def __init__(self) -> None:
        self.sent: list[Email] = []  # kept so tests and local runs can see what would have gone out

    def send(self, email: Email) -> None:
        self.sent.append(email)
        log.info("Email (not sent, EMAIL_PROVIDER=console) to %s: %s", email.to, email.subject)


class BrevoEmail:
    URL = "https://api.brevo.com/v3/smtp/email"

    def __init__(self, api_key: str, sender_email: str, sender_name: str, timeout: float = 15.0) -> None:
        if not api_key or not sender_email:
            raise RuntimeError("EMAIL_PROVIDER=brevo needs BREVO_API_KEY and EMAIL_FROM.")
        self.api_key = api_key
        self.sender = {"email": sender_email, "name": sender_name}
        self.timeout = timeout

    def send(self, email: Email) -> None:
        headers = {"api-key": self.api_key, "accept": "application/json"}
        res = requests.post(self.URL, timeout=self.timeout, headers=headers,
                            json={"sender": self.sender, "to": [{"email": email.to}], "subject": email.subject,
                                  "textContent": email.text, "htmlContent": email.html,
                                  "headers": {"List-Unsubscribe": f"<{email.unsubscribe_url}>",
                                              "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}})
        if res.status_code >= 400:
            raise RuntimeError(f"Brevo refused the email ({res.status_code}): {res.text[:200]}")


def make_sender(settings) -> EmailSender:
    if settings.email_provider == "brevo":
        return BrevoEmail(settings.brevo_api_key, settings.email_from, settings.email_from_name)
    return ConsoleEmail()
