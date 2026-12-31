"""Where this site's lessons come from: written here, or published ones (settings 3, L1 to L4)."""

from collections.abc import Iterator

import requests
from django.conf import settings

from code_api import site
from code_api.config.env import PUBLISHED, is_package_address
from code_api.content import services as content
from code_api.installation.services import Group, NotThat, Option, Values
from code_api.landing import _github
from code_api.landing._follow import follow_main
from code_api.landing._packages import BY_HAND
from code_api.steps import Step

SECONDS = 10  # an operator waits for it


def _pinned() -> tuple[str, str] | None:
    """`.env` says it by naming a source; `Env` refuses two."""
    if settings.CODE_CONTENT_PACKAGES is not None:
        return "CODE_CONTENT_PACKAGES", "published"
    if settings.CODE_GITHUB_APP is not None:
        return "CODE_GITHUB_APP_ID", "here"
    if settings.CODE_CONTENT_ROOT is not None:
        return "CODE_CONTENT_ROOT", "here"
    return None


def _address(value: str) -> str:
    if value != BY_HAND and not is_package_address(value):
        raise NotThat("The address begins with https:// and leads to a file.")
    return value


def _something_there(now: Values) -> None:
    address = now["lessons.address"]
    if now["lessons.from"] != "published" or address is None or address == BY_HAND:
        return
    try:
        with requests.get(address, stream=True, timeout=SECONDS) as answer:
            answer.raise_for_status()
    except requests.RequestException as error:
        response = error.response
        why = type(error).__name__ if response is None else f"it answers {response.status_code}"
        raise NotThat(f"No published lessons could be found at that address ({why}).") from error


GROUPS = (
    Group(
        key="lessons",
        title="Lessons",
        first=True,
        options=(
            Option(
                key="lessons.from",
                label="Where they come from",
                help="Drafts and the GitHub App are kept when you show published ones.",
                variable="CODE_CONTENT_PACKAGES",
                kind="pick",
                choices=(("here", "Written here"), ("published", "Published ones")),
                default=lambda: str(settings.CODE_CONTENT_DEFAULT),
                pins=_pinned,
            ),
            Option(
                key="lessons.address",
                label="Address of the published ones",
                help="Asked for new ones once a day.",
                variable="CODE_CONTENT_PACKAGES",
                default=PUBLISHED,
                check=_address,
            ),
        ),
        check=_something_there,
        after=lambda: follow_main.delay(),
    ),
)


def steps() -> Iterator[Step]:
    if site.authoring():
        yield Step(
            says="Connect GitHub, where lessons land",
            done=_github.configured() or settings.CODE_CONTENT_ROOT is not None,
            link="/studio/settings#settings-github",
        )
    else:
        yield Step(
            says="Have lessons to show",
            done=content.has_lessons(),
            link="/studio/settings#settings-lessons",
        )
