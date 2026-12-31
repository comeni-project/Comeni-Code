"""Mail, by the settings as they are at each send (settings 2, P3): the server that is set; else the
log, on this computer; else nowhere, since a real site's log must hold no code and no link."""

import smtplib
from collections.abc import Sequence
from typing import Any

from django.conf import settings
from django.core.mail import EmailMessage
from django.core.mail.backends.base import BaseEmailBackend
from django.core.mail.backends.console import EmailBackend as Console
from django.core.mail.backends.dummy import EmailBackend as Nowhere
from django.core.mail.backends.smtp import EmailBackend as SMTP

from code_api.errors import DomainError
from code_api.installation import services as installation

# How long a request waits for the relay: one that hangs would hold a web worker.
SECONDS = 10


class MailNotSent(DomainError):
    """What the mail server answered to a test, in a sentence."""

    code, status = "CA0126", 502


class Backend(BaseEmailBackend):
    def __init__(self, **given: Any) -> None:
        self.given = given
        super().__init__(**given)

    def send_messages(self, email_messages: Sequence[EmailMessage]) -> int:
        now = installation.values("mail")
        if now["mail.host"] is None:
            unsent: type[BaseEmailBackend] = Console if installation.only_here() else Nowhere
            return unsent(**self.given).send_messages(email_messages) or 0
        for message in email_messages:
            if now["mail.from"] and message.from_email == settings.DEFAULT_FROM_EMAIL:
                message.from_email = now["mail.from"]
        server = SMTP(
            host=now["mail.host"],
            port=int(now["mail.port"] or 0),
            username=now["mail.user"] or "",
            password=now["mail.password"] or "",
            use_tls=now["mail.security"] == "starttls",
            use_ssl=now["mail.security"] == "tls",
            timeout=SECONDS,
            **self.given,
        )
        return server.send_messages(email_messages) or 0


def test(to: str) -> None:
    """One message to the operator who asked, or `MailNotSent`."""
    message = EmailMessage(
        subject="Comeni Code can send mail",
        body=f"This is the test you asked for at {settings.CODE_WEB_ORIGIN}.\n",
        to=[to],
    )
    try:
        message.send()
    except smtplib.SMTPAuthenticationError as error:
        raise MailNotSent("The mail server refuses this user or password.") from error
    except smtplib.SMTPSenderRefused as error:
        raise MailNotSent("The mail server refuses this sender.") from error
    except smtplib.SMTPRecipientsRefused as error:
        raise MailNotSent(f"The mail server does not take mail for {to}.") from error
    except smtplib.SMTPException as error:
        said = f"The mail server did not take it ({type(error).__name__}). Is its protection right?"
        raise MailNotSent(said) from error
    except ValueError as error:  # `.env` may hold what the page would refuse
        said = "No mail can be made with these settings. Look at the sender and the server's name."
        raise MailNotSent(said) from error
    except OSError as error:  # no such name, refused, hangs, or its certificate is not trusted
        said = f"The mail server cannot be reached ({type(error).__name__})."
        raise MailNotSent(f"{said} Check its name, its port and its protection.") from error
