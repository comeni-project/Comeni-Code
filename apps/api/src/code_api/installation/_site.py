"""This site's own settings, and what its files say, which the page only shows (S11)."""

from collections.abc import Iterator

from django.conf import settings

from code_api import site
from code_api.config.limits import RUN_BY
from code_api.installation.schemas import InFilesOut
from code_api.installation.services import NotThat, Option


def _short(value: str) -> str:
    if len(value) > RUN_BY:
        raise NotThat(f"Who runs this site takes at most {RUN_BY} characters.")
    return value


OPTIONS = (
    Option(
        key="site.run_by",
        label="Who runs this site",
        help="A name and how to reach them, as the privacy page shows it.",
        variable="CODE_RUN_BY",
        check=_short,
    ),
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
    yield InFilesOut(
        label="Mail",
        value="Sent" if site.sends_mail() else "Not sent",
        variable="CODE_SMTP_HOST",
    )
    yield InFilesOut(
        label="Sign-up",
        value="Open to anyone" if site.sign_up_open() else "Only people you add",
        variable="CODE_SIGN_UP",
    )
