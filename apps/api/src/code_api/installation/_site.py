"""This site's own settings: who runs it, its mail and its sign-up (settings 1, S11; settings 2, P3
and P4); and what its files say, which the page only shows."""

import re
from collections.abc import Iterator
from email.utils import formataddr, parseaddr

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from code_api import site, steps
from code_api.config.limits import RUN_BY
from code_api.installation import services as installation
from code_api.installation.schemas import InFilesOut
from code_api.installation.services import Group, NotThat, Option, Values, only_here
from code_api.notices import Notice
from code_api.steps import Step


def _short(value: str) -> str:
    if len(value) > RUN_BY:
        raise NotThat(f"Who runs this site takes at most {RUN_BY} characters.")
    return value


def _host(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_.-]+|\[?[0-9A-Fa-f:.]+\]?", value) is None:
        raise NotThat(
            "The mail server is a name, like smtp.example.org, with no address before it."
        )
    try:
        value.encode("idna")
    except UnicodeError:
        raise NotThat("That is not a mail server's name.") from None
    return value.strip("[]")


def _ascii(value: str) -> str:
    if not value.isascii():
        raise NotThat("Mail servers take only plain letters, digits and signs here.")
    return value


def _port(value: str) -> str:
    if not value.isascii() or not value.isdigit() or not 0 < int(value) < 65536:
        raise NotThat("The port is a number from 1 to 65535.")
    return str(int(value))


def _sender(value: str) -> str:
    try:
        validate_email(parseaddr(value)[1])
    except ValidationError:
        said = "The sender is an email address, or a name and one: Code <code@lab.org>."
        raise NotThat(said) from None
    name, address = parseaddr(value)
    if not name.isprintable() or not address.isascii():
        raise NotThat("The sender is one line, and its address is in plain letters.")
    return formataddr((name, address))  # quoted where it must be, as in "Dr. Lab"


def _mail_that_sign_up_needs(now: Values) -> None:
    if now["mail.host"] is None:
        if site.sign_up_open() and not only_here():
            raise NotThat("Sign-up is open and needs mail. Close it first.")
        return
    if now["mail.from"] is None:
        raise NotThat("Say who mail comes from: most servers refuse one with no sender of theirs.")


def _sign_up_that_can_finish(now: Values) -> None:
    if now["people.sign_up"] == "open" and not site.sends_mail():
        raise NotThat("Nobody could finish signing up: set up mail first.")


def _without_a_server() -> str | None:
    return "Without a server, mail is written to this computer's log." if only_here() else None


GROUPS = (
    Group(
        key="site",
        title="This site",
        options=(
            Option(
                key="site.run_by",
                label="Who runs this site",
                help="A name and how to reach them, as the privacy page shows it.",
                variable="CODE_RUN_BY",
                check=_short,
            ),
        ),
    ),
    Group(
        key="mail",
        title="Mail",
        help="For sign-up codes and password links.",
        options=(
            Option(
                key="mail.host",
                label="Mail server",
                help="Its name, like smtp.example.org. Empty: no mail.",
                variable="CODE_SMTP_HOST",
                check=_host,
            ),
            Option(
                key="mail.security",
                label="Protection",
                help="STARTTLS is usual on port 587, TLS on 465.",
                variable="CODE_SMTP_SECURITY",
                kind="pick",
                choices=(("starttls", "STARTTLS"), ("tls", "TLS"), ("none", "None")),
                default="starttls",
            ),
            Option(
                key="mail.port",
                label="Port",
                help="",
                variable="CODE_SMTP_PORT",
                default="587",
                check=_port,
            ),
            Option(
                key="mail.user",
                label="User",
                help="Empty where the server asks for none.",
                variable="CODE_SMTP_USER",
                check=_ascii,
            ),
            Option(
                key="mail.password",
                label="Password",
                help="",
                variable="CODE_SMTP_PASSWORD",
                kind="secret",
                check=_ascii,
                bound_to=("mail.host", "mail.port", "mail.security", "mail.user"),
                goes_with="mail.user",
            ),
            Option(
                key="mail.from",
                label="Sender",
                help="Like Comeni Code <noreply@example.org>.",
                variable="CODE_EMAIL_FROM",
                check=_sender,
            ),
        ),
        check=_mail_that_sign_up_needs,
        note=_without_a_server,
        tries="Send me a test",
    ),
    Group(
        key="people",
        title="Sign-up",
        options=(
            Option(
                key="people.sign_up",
                label="Who can make an account",
                help="",
                variable="CODE_SIGN_UP",
                kind="pick",
                choices=(("closed", "Only people I add"), ("open", "Anyone 13 or older")),
                default="closed",
            ),
        ),
        check=_sign_up_that_can_finish,
    ),
)


def notices() -> Iterator[Notice]:
    if settings.CODE_SIGN_UP == "open" and not site.sends_mail():
        yield Notice(
            says="CODE_SIGN_UP=open in .env, but without mail nobody could finish signing up, so "
            "it stays closed. Set up mail on the Settings page."
        )
    for option in installation.lost():
        yield Notice(
            says=f"A kept secret cannot be read any more: {option.label.lower()} ({option.key}). "
            "Enter it again on the Settings page."
        )
    yield from _to_set_up()


def _to_set_up() -> Iterator[Notice]:
    if settings.CODE_RELEASE and (left := steps.left()):  # development says nothing
        noun = "step is" if left == 1 else "steps are"
        yield Notice(says=f"{left} {noun} left to set up this site: see the Settings page.")


def site_steps() -> Iterator[Step]:
    yield Step(
        says="Say who runs this site",
        done=installation.get("site", "site.run_by") is not None,
        link="/studio/settings#settings-site",
    )
    yield Step(
        says="Set up mail, for sign-up and forgotten passwords",
        done=installation.get("mail", "mail.host") is not None,
        needed=False,
        link="/studio/settings#settings-mail",
    )


def _backups() -> str:
    """The kind of place, never its address, which may hold a password."""
    where: str | None = settings.CODE_BACKUPS
    if where is None:
        return "Not set up"
    return {"folder": "To the folder beside the site", "none": "Copied your own way"}.get(
        where, f"To another server ({where.split(':', 1)[0]})"
    )


def in_files() -> Iterator[InFilesOut]:
    origin: str = settings.CODE_WEB_ORIGIN
    yield InFilesOut(label="Address", value=origin, variable="CODE_WEB_ORIGIN")
    yield InFilesOut(label="Backups", value=_backups(), variable="CODE_BACKUPS")
