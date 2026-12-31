"""What an operator is told (self-hosting part 7, I8)."""

from datetime import timedelta
from typing import Any

import pytest
import requests
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from code_api.accounts.models import User
from code_api.celery import at_start, beat
from code_api.content._builds import FORMAT, reader
from code_api.content.models import ContentPackage, IndexBuild
from code_api.health import releases
from code_api.landing import _packages as packages

pytestmark = pytest.mark.django_db
ADDRESS = "https://content.example/newest"


@pytest.fixture(autouse=True)
def _a_package_site(settings: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr("code_api.steps.left", lambda: 0)  # said by their own tests
    settings.CODE_CONTENT_PACKAGES, settings.CODE_RELEASE = ADDRESS, 7
    settings.CODE_BACKUPS = "none"  # said by their own tests
    cache.clear()
    yield
    cache.clear()


def told(client: Client, who: User) -> list[dict[str, Any]]:
    client.force_login(who)
    answer = client.get("/api/studio/notices")
    assert answer.status_code == 200
    found: list[dict[str, Any]] = answer.json()
    return found


def says(client: Client, who: User) -> list[str]:
    return [notice["says"] for notice in told(client, who)]


def github(monkeypatch: pytest.MonkeyPatch, *tags: str, status: int = 200) -> list[str]:
    asked: list[str] = []

    def get(url: str, **_: Any) -> requests.Response:
        asked.append(url)
        answer = requests.Response()
        answer.status_code = status
        some = [{"tag_name": tag, "draft": tag == "release-99", "html_url": tag} for tag in tags]
        answer.json = lambda **_: some  # type: ignore[method-assign]
        return answer

    monkeypatch.setattr(requests, "get", get)
    return asked


def test_nothing_is_said_while_nothing_is_wrong(client: Client, otto: User) -> None:
    assert told(client, otto) == []


@pytest.mark.parametrize("who", ["ada", "grace"])
def test_only_operators_are_told(client: Client, who: str, request: pytest.FixtureRequest) -> None:
    client.force_login(request.getfixturevalue(who))
    assert client.get("/api/studio/notices").status_code == 403


def test_a_newer_release(client: Client, otto: User, monkeypatch: pytest.MonkeyPatch) -> None:
    github(monkeypatch, "release-9", "release-10", "release-99", "v11", "release-7")
    releases.ask()
    assert told(client, otto) == [
        {"says": "Release 10 is out; this site runs release 7.", "link": "release-10"}
    ]
    github(monkeypatch, status=500)
    releases.ask()  # GitHub is down: what was known stands
    assert len(told(client, otto)) == 1


def test_this_release_is_no_news(
    client: Client, otto: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    github(monkeypatch, "release-7", "release-6")
    releases.ask()
    assert told(client, otto) == []


def test_development_asks_nobody(settings: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = github(monkeypatch, "release-9")
    settings.CODE_RELEASE = 0
    releases.ask()
    assert asked == []


def test_it_is_asked_daily_and_at_a_start() -> None:
    assert beat()["health-releases"]["schedule"] == 24 * 3600
    assert "code_api.health.releases.ask" in at_start()


def built(version: int, outcome: str) -> None:
    commit = f"{version:040x}"
    IndexBuild.objects.create(
        commit=commit,
        version=version,
        outcome=outcome,
        source="package",
        reader=reader(),
        format=FORMAT,
        node_count=3,
    )
    ContentPackage.objects.create(version=version, commit=commit, data=b"")


def test_content_this_release_cannot_read(client: Client, otto: User) -> None:
    said = "Content 8 needs a newer release of Comeni Code."
    built(8, IndexBuild.Outcome.REFUSED)
    assert says(client, otto) == [f"{said} Readers see no lessons."]
    built(7, IndexBuild.Outcome.APPLIED)
    assert says(client, otto) == [f"{said} Readers see content 7."]
    IndexBuild.objects.filter(version=8).update(outcome=IndexBuild.Outcome.APPLIED)
    assert says(client, otto) == []


def test_content_that_could_not_be_asked_for(
    client: Client, otto: User, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fails(address: str) -> None:
        raise ValueError("no")

    built(7, IndexBuild.Outcome.APPLIED)
    monkeypatch.setattr(packages, "_fetch", fails)
    ContentPackage.objects.update(asked_at=timezone.now() - timedelta(hours=47))
    packages.ask(ADDRESS)
    assert says(client, otto) == []
    since = timezone.now() - timedelta(hours=49)
    ContentPackage.objects.update(asked_at=since)
    cache.clear()  # Redis forgets at a restart, and the notice must not
    packages.ask(ADDRESS)
    assert says(client, otto) == [
        f"No newer content could be asked for since {since.day} {since:%B}."
    ]
    settings.CODE_CONTENT_PACKAGES = "files"  # nobody asks
    assert says(client, otto) == []
    settings.CODE_CONTENT_PACKAGES = ADDRESS
    monkeypatch.setattr(packages, "_fetch", lambda address: None)
    packages.ask(ADDRESS, now=True)
    assert says(client, otto) == []


def test_a_writing_site_hears_nothing_of_packages(
    client: Client, otto: User, settings: Any
) -> None:
    built(8, IndexBuild.Outcome.REFUSED)
    settings.CODE_CONTENT_PACKAGES = None
    assert told(client, otto) == []
