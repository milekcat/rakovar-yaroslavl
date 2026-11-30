"""TLS-only SMTP transport. No network activity until explicitly called."""
import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import make_msgid
from email.headerregistry import Address


@dataclass(frozen=True)
class MailConfig:
    host: str
    username: str
    password: str = field(repr=False)
    sender: str
    port: int = 465
    tls_mode: str | None = None

    @classmethod
    def from_env(cls):
        if os.getenv("RAKOVAR_MAIL_ENABLED") != "1":
            raise RuntimeError("mail_disabled")
        config = cls(
            host=os.environ["RAKOVAR_MAIL_HOST"],
            username=os.environ["RAKOVAR_MAIL_USERNAME"],
            password=os.environ["RAKOVAR_MAIL_PASSWORD"],
            sender=os.environ["RAKOVAR_MAIL_SENDER"],
            port=int(os.getenv("RAKOVAR_MAIL_PORT", "465")),
            tls_mode=os.getenv("RAKOVAR_MAIL_TLS_MODE") or None,
        )
        config.validate()
        return config

    def validate(self):
        if not all((self.host, self.username, self.password, self.sender)):
            raise ValueError("mail_config_incomplete")
        if (type(self.port) is not int or not 1<=self.port<=65535 or
                (self.tls_mode is None and self.port not in (465,587)) or self.tls_mode not in (None,'implicit','starttls')):
            raise ValueError("mail_port_not_supported")
        _address(self.sender)


def _address(value):
    if not isinstance(value, str) or any(c in value for c in "\r\n"):
        raise ValueError("invalid_address")
    address = Address(addr_spec=value)
    if not address.username or not address.domain:
        raise ValueError("invalid_address")
    return address.addr_spec


def build_message(config, recipient, subject, body):
    config.validate()
    if not isinstance(subject, str) or any(c in subject for c in "\r\n"):
        raise ValueError("invalid_subject")
    if not isinstance(body, str) or len(body.encode("utf-8")) > 256_000:
        raise ValueError("invalid_body")
    message = EmailMessage()
    message["From"] = _address(config.sender)
    message["To"] = _address(recipient)
    message["Subject"] = subject
    message["Message-ID"] = make_msgid(domain=Address(addr_spec=config.sender).domain)
    message.set_content(body)
    return message


def submit(config, message):
    """Submit one plain-text message; caller owns durable outbox and retry policy.

    A disconnect after DATA is ambiguous: never automatically retry blindly.
    SMTP acceptance is not proof of final delivery.
    """
    config.validate()
    if message.get_all("From") != [config.sender] or message.get_all("Bcc") or message.get_all("Cc"):
        raise ValueError("invalid_envelope")
    recipients = message.get_all("To") or []
    if len(recipients) != 1:
        raise ValueError("invalid_envelope")
    recipient = _address(str(recipients[0]))
    context = ssl.create_default_context()
    starttls=config.tls_mode=='starttls' if config.tls_mode else config.port==587
    if not starttls:
        connection = smtplib.SMTP_SSL(config.host, config.port, timeout=10, context=context)
    else:
        connection = smtplib.SMTP(config.host, config.port, timeout=10)
    with connection as client:
        if starttls:
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
        client.login(config.username, config.password)
        return client.send_message(message, from_addr=config.sender, to_addrs=[recipient])
