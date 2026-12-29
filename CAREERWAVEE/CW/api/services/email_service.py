"""
Email delivery abstraction for CareerWave password recovery.
Supports:
- DisabledEmailProvider (default when password recovery/email is not configured)
- MockEmailProvider (in-memory capture for offline automated tests)
- SMTPEmailProvider (explicitly configured SMTP with STARTTLS/SSL and timeouts)
"""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Optional

_logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    """Raised when an email provider fails to deliver a message."""


class EmailDeliveryDisabledError(EmailDeliveryError):
    """Raised when email delivery is disabled or unconfigured."""


class EmailProvider:
    """Abstract email provider interface."""

    name: str = "base"

    def send_email(self, to_email: str, subject: str, text_body: str, html_body: str = "") -> None:
        raise NotImplementedError


class DisabledEmailProvider(EmailProvider):
    """Fail-closed provider used when email delivery is disabled or unconfigured."""

    name = "disabled"

    def send_email(self, to_email: str, subject: str, text_body: str, html_body: str = "") -> None:
        raise EmailDeliveryDisabledError("Email delivery is disabled or not configured.")


class MockEmailProvider(EmailProvider):
    """In-memory email provider for deterministic offline testing."""

    name = "mock"

    def __init__(self, fail_with: Optional[Exception] = None):
        self.sent_messages: list[dict[str, str]] = []
        self.fail_with = fail_with

    def send_email(self, to_email: str, subject: str, text_body: str, html_body: str = "") -> None:
        if self.fail_with is not None:
            raise EmailDeliveryError(str(self.fail_with)) from self.fail_with
        self.sent_messages.append({
            "to": to_email,
            "subject": subject,
            "text_body": text_body,
            "html_body": html_body,
        })

    def clear(self) -> None:
        self.sent_messages.clear()


class SMTPEmailProvider(EmailProvider):
    """SMTP email provider using explicit configuration and strict timeouts."""

    name = "smtp"

    def __init__(
        self,
        host: str,
        port: int,
        from_email: str,
        username: str = "",
        password: str = "",
        use_tls: bool = True,
        timeout: float = 10.0,
    ):
        self.host = host
        self.port = port
        self.from_email = from_email
        self.username = username
        self.password = password
        self.use_tls = use_tls
        self.timeout = timeout

    def send_email(self, to_email: str, subject: str, text_body: str, html_body: str = "") -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.from_email
        msg["To"] = to_email
        msg.set_content(text_body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")

        try:
            if self.port == 465:
                with smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout) as server:
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as server:
                    if self.use_tls:
                        server.starttls()
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
        except Exception as exc:
            _logger.warning("SMTP delivery failed: %s", type(exc).__name__)
            raise EmailDeliveryError("Email delivery failed") from exc


def get_email_provider(flask_app=None) -> EmailProvider:
    """Resolve the configured EmailProvider; fails closed to DisabledEmailProvider."""
    if flask_app is not None:
        injected = flask_app.config.get("EMAIL_PROVIDER")
        if injected is not None:
            return injected

    provider_name = os.environ.get("CAREERWAVE_EMAIL_PROVIDER", "disabled").strip().lower()
    if provider_name == "mock":
        return MockEmailProvider()
    if provider_name == "smtp":
        host = os.environ.get("SMTP_HOST", "").strip()
        from_email = os.environ.get("CAREERWAVE_EMAIL_FROM", "").strip()
        if not host or not from_email:
            return DisabledEmailProvider()
        try:
            port = int(os.environ.get("SMTP_PORT", "587"))
        except ValueError:
            port = 587
        username = os.environ.get("SMTP_USERNAME", "").strip()
        password = os.environ.get("SMTP_PASSWORD", "")
        use_tls = os.environ.get("SMTP_USE_TLS", "true").strip().lower() in ("1", "true", "yes")
        return SMTPEmailProvider(
            host=host,
            port=port,
            from_email=from_email,
            username=username,
            password=password,
            use_tls=use_tls,
        )
    return DisabledEmailProvider()
