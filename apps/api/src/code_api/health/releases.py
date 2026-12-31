"""Whether a newer release is out (self-hosting part 7, I8). Asked once a day and when a worker
starts, of GitHub alone, by a site that runs a release; development asks nobody."""

import logging
import re
from collections.abc import Iterator

import requests
from celery import shared_task
from django.conf import settings
from django.core.cache import cache

from code_api.notices import Notice

log = logging.getLogger(__name__)
# Every release is a pre-release until upgrades are proved, so GitHub's *latest* finds none: the
# newest is the highest number (part 6, L1).
RELEASES = "https://api.github.com/repos/comeni-project/Comeni-Code/releases?per_page=100"
NEWEST_KEY = "health:releases:newest"
TIMEOUT = (10, 30)  # seconds to connect, and to answer


@shared_task(name="code_api.health.releases.ask")
def ask() -> None:
    """Remember the newest release; when GitHub does not answer, what was known stands."""
    if not settings.CODE_RELEASE:
        return
    try:
        answer = requests.get(RELEASES, headers={"User-Agent": "Comeni-Code"}, timeout=TIMEOUT)
        answer.raise_for_status()
        out = {
            int(named[1]): release["html_url"]
            for release in answer.json()
            if not release["draft"]
            and (named := re.fullmatch(r"release-([1-9][0-9]*)", release["tag_name"]))
        }
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        log.warning("releases could not be asked for: %s", error)
        return
    if out:
        cache.set(NEWEST_KEY, {"number": max(out), "link": out[max(out)]}, None)


def notices() -> Iterator[Notice]:
    newest = cache.get(NEWEST_KEY)
    if settings.CODE_RELEASE and newest is not None and newest["number"] > settings.CODE_RELEASE:
        yield Notice(
            says=f"Release {newest['number']} is out; this site runs release "
            f"{settings.CODE_RELEASE}.",
            link=newest["link"],
        )
