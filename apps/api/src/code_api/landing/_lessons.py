"""Where this site's lessons come from: written here, or published ones (settings 3, L1 to L4)."""

from collections.abc import Iterator

import requests
from django.conf import settings

from code_api import site
from code_api.config.env import PUBLISHED
from code_api.content import services as content
from code_api.installation.services import Group, NotThat, Option, Values
from code_api.landing import _github
from code_api.landing._follow import follow_main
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


def _something_there(now: Values) -> None:
    """Or the site would be left with nothing to read (L3)."""
    if now["lessons.from"] != "published" or content.packages().exists():
        return
    try:
        with requests.get(PUBLISHED, stream=True, timeout=SECONDS) as answer:
            answer.raise_for_status()
    except requests.RequestException as error:
        raise NotThat(
            "No published lessons can be found now, so there is nothing to show."
        ) from error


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
        ),
        check=_something_there,
        after=lambda: follow_main.delay(),
    ),
)


def steps() -> Iterator[Step]:
    if site.authoring():
        yield Step(
            says="Connect GitHub, where lessons land",
            done=_github.configured(),
            link="/studio/settings#settings-github",
        )
    else:
        yield Step(
            says="Have lessons to show",
            done=content.shows_a_package(),
            link="/studio/settings#settings-lessons",
        )
