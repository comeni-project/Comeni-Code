"""Where lessons come from, chosen on the Settings page (settings 3, L1 to L4), and what is left to
set up (L5). Needs Compose's Postgres."""

import io
from pathlib import Path
from typing import Any

import pytest
import requests
from django.core.management import call_command
from django.test import Client
from github_stub import APP
from places import SALMON

from code_api import notices, site, steps
from code_api.accounts.models import User
from code_api.config.env import PUBLISHED
from code_api.content.index import rebuild_index
from code_api.installation.models import Kept
from code_api.landing import services as landing
from code_api.landing.models import GitHubLink, Landing
from code_api.landing.services import PackageSource

pytestmark = pytest.mark.django_db(transaction=True)
BASE = "/api/studio/settings"


@pytest.fixture(autouse=True)
def followed(settings: Any, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    settings.CODE_CONTENT_ROOT = None
    asked: list[int] = []
    monkeypatch.setattr(landing.follow_main, "delay", lambda: asked.append(1))
    return asked


@pytest.fixture(autouse=True)
def published(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """What our address answers, to change in a test."""
    status = [200]

    def get(url: str, **_: Any) -> requests.Response:
        assert url == PUBLISHED
        answer = requests.Response()
        answer.status_code, answer.raw = status[0], io.BytesIO()
        return answer

    monkeypatch.setattr("code_api.landing._lessons.requests.get", get)
    return status


@pytest.fixture
def operator(otto: User) -> Client:
    client = Client()
    client.force_login(otto)
    return client


def choose(client: Client, where: str) -> Any:
    given = {"values": {"lessons.from": where}}
    return client.put(f"{BASE}/lessons", given, content_type="application/json")


def group(client: Client) -> Any:
    return client.get(BASE).json()["groups"][0]


def test_a_site_changes_both_ways_at_once(operator: Client, followed: list[int]) -> None:
    assert group(operator)["key"] == "lessons" and site.authoring()
    assert landing.configured_source() is None
    answer = choose(operator, "published")
    assert answer.status_code == 200, answer.content
    assert not site.authoring() and landing.configured_source() == PackageSource(PUBLISHED)
    assert followed == [1]
    assert operator.get("/api/studio/drafts").json()["code"] == "CA0118"
    assert Client().get("/api/me").json()["site"]["authoring"] is False
    assert choose(operator, "here").status_code == 200
    assert site.authoring() and operator.get("/api/studio/drafts").status_code == 200


def test_nothing_published_is_not_chosen(operator: Client, published: list[int]) -> None:
    published[0] = 404
    answer = choose(operator, "published")
    assert answer.status_code == 422 and "nothing to show" in answer.json()["detail"]
    assert site.authoring() and not Kept.objects.exists()


def test_a_queued_landing_waits_for_the_site_to_write_again(
    operator: Client, settings: Any
) -> None:
    made = Landing.objects.create(repository="ada/lessons")
    choose(operator, "published")
    landing.land(str(made.public_id))
    assert Landing.objects.get().state == "pending"


def test_a_kept_app_can_be_disconnected_where_published_ones_are_shown(operator: Client) -> None:
    GitHubLink.objects.create(app_id="1", slug="s", key_sealed=b"x", repository="ada/lessons")
    choose(operator, "published")
    assert operator.get("/api/studio/github").json()["app_id"] == "1"
    assert operator.delete("/api/studio/github").json()["status"] == "off"


def test_a_site_that_begins_to_write_keeps_its_lessons_through_an_upgrade(
    operator: Client, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No repository yet, and the new release reads another form of the index."""
    read: list[object] = []
    where = "code_api.landing.management.commands.first_content"
    monkeypatch.setattr(f"{where}.follow", lambda source, wait: read.append(source))
    call_command("first_content", str(tmp_path / "x"))
    assert read == [PackageSource(None)]


def test_readers_and_the_operator_are_told_which_lessons_show(
    operator: Client, settings: Any
) -> None:
    rebuild_index(SALMON, commit="c0", source="github")
    choose(operator, "published")
    assert "Have lessons to show" in left(operator)
    assert any("have not come yet" in notice.says for notice in notices.now())


def test_what_files_say_is_locked(operator: Client, settings: Any) -> None:
    settings.CODE_CONTENT_PACKAGES = "files"
    assert not site.authoring() and landing.configured_source() == PackageSource(None)
    assert group(operator)["locked"] == "CODE_CONTENT_PACKAGES"
    settings.CODE_CONTENT_PACKAGES, settings.CODE_CONTENT_DEFAULT = None, "published"
    settings.CODE_CONTENT_ROOT = SALMON
    assert site.authoring() and group(operator)["locked"] == "CODE_CONTENT_ROOT"
    settings.CODE_CONTENT_ROOT, settings.CODE_GITHUB_APP = None, APP
    assert site.authoring() and group(operator)["locked"] == "CODE_GITHUB_APP_ID"
    assert choose(operator, "published").json()["code"] == "CA0124"


def test_an_installed_site_begins_with_the_published_ones(operator: Client, settings: Any) -> None:
    settings.CODE_CONTENT_DEFAULT = "published"
    assert not site.authoring() and landing.configured_source() == PackageSource(PUBLISHED)
    assert group(operator)["locked"] is None
    assert choose(operator, "here").status_code == 200 and site.authoring()
    assert list(Kept.objects.values_list("key", flat=True)) == ["lessons.from"]


# ── What is left to set up ──


def left(client: Client) -> set[str]:
    return {step["says"] for step in client.get(BASE).json()["steps"] if not step["done"]}


def test_each_step_is_done_when_it_is_so(operator: Client, settings: Any, grace: User) -> None:
    settings.CODE_RELEASE, settings.CODE_BACKUPS = 1, None
    before = left(operator)
    assert steps.left() == 3
    assert any("3 steps are left" in notice.says for notice in notices.now())
    settings.CODE_RUN_BY = "A lab"
    settings.CODE_BACKUPS, settings.CODE_GITHUB_APP = "none", APP
    settings.CODE_SMTP_HOST = "smtp.example.org"
    done = before - left(operator)
    assert done == {
        "Say who runs this site",
        "Connect GitHub, where lessons land",
        "Set up backups, on the server: ./site backup",
        "Set up mail, for sign-up and forgotten passwords",
    }
    assert steps.left() == 0 and not any("left to set up" in each.says for each in notices.now())
    settings.CODE_GITHUB_APP = None
    choose(operator, "published")
    assert "Have lessons to show" in left(operator)
    rebuild_index(SALMON, commit="1", source="package", version=1)
    assert "Have lessons to show" not in left(operator)


def test_a_checkout_asks_for_no_backups_and_says_no_notice(operator: Client, settings: Any) -> None:
    settings.CODE_RELEASE = None
    assert not any("backups" in says for says in left(operator))
    assert not any("left to set up" in notice.says for notice in notices.now())
