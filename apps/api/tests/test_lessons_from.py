"""Where lessons come from, chosen on the Settings page (settings 3, L1 to L4), and what is left to
set up (L5). Needs Compose's Postgres."""

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest
from django.test import Client
from github_stub import APP
from places import SALMON

from code_api import notices, site, steps
from code_api.accounts.models import User
from code_api.config.env import PUBLISHED
from code_api.content.index import rebuild_index
from code_api.installation.models import Kept
from code_api.landing import services as landing
from code_api.landing.services import PackageSource

pytestmark = pytest.mark.django_db(transaction=True)
BASE = "/api/studio/settings"


@pytest.fixture(autouse=True)
def followed(settings: Any, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    settings.CODE_CONTENT_ROOT = None
    asked: list[int] = []
    monkeypatch.setattr(landing.follow_main, "delay", lambda: asked.append(1))
    return asked


@pytest.fixture
def address() -> Iterator[str]:
    class Answers(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200 if self.path == "/lessons.tar.gz" else 404)
            self.end_headers()

        def log_message(self, *_: Any) -> None: ...

    server = HTTPServer(("127.0.0.1", 0), Answers)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/lessons.tar.gz"
    server.shutdown()
    server.server_close()


@pytest.fixture
def operator(otto: User) -> Client:
    client = Client()
    client.force_login(otto)
    return client


def choose(client: Client, where: str, address: str | None = None) -> Any:
    values = {"lessons.from": where, "lessons.address": address}
    return client.put(f"{BASE}/lessons", {"values": values}, content_type="application/json")


def group(client: Client) -> Any:
    return client.get(BASE).json()["groups"][0]


def test_a_site_changes_both_ways_at_once(
    operator: Client, address: str, followed: list[int]
) -> None:
    assert group(operator)["key"] == "lessons" and site.authoring()
    assert landing.configured_source() is None
    answer = choose(operator, "published", address)
    assert answer.status_code == 200, answer.content
    assert not site.authoring() and landing.configured_source() == PackageSource(address)
    assert followed == [1]
    assert operator.get("/api/studio/drafts").json()["code"] == "CA0118"
    assert Client().get("/api/me").json()["site"]["authoring"] is False
    assert choose(operator, "here").status_code == 200
    assert site.authoring() and operator.get("/api/studio/drafts").status_code == 200


@pytest.mark.parametrize(
    ("path", "says"),
    [
        ("nothing-here", "answers 404"),
        (None, "ConnectionError"),
        ("file:///etc/passwd", "https://"),
    ],
)
def test_an_address_with_nothing_is_not_kept(
    operator: Client, address: str, path: str | None, says: str
) -> None:
    given = {None: "http://127.0.0.1:9/x", "nothing-here": f"{address}x"}.get(path, path)
    answer = choose(operator, "published", given)
    assert answer.status_code == 422 and says in answer.json()["detail"]
    assert site.authoring() and not Kept.objects.exists()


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
    assert choose(operator, "here", PUBLISHED).status_code == 200 and site.authoring()
    assert list(Kept.objects.values_list("key", flat=True)) == ["lessons.from"]  # no default


# ── What is left to set up ──


def left(client: Client) -> set[str]:
    return {step["says"] for step in client.get(BASE).json()["steps"] if not step["done"]}


def test_each_step_is_done_when_it_is_so(
    operator: Client, settings: Any, grace: User, address: str
) -> None:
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
    choose(operator, "published", address)
    assert "Have lessons to show" in left(operator)
    rebuild_index(SALMON)
    assert "Have lessons to show" not in left(operator)


def test_a_checkout_asks_for_no_backups_and_says_no_notice(operator: Client, settings: Any) -> None:
    settings.CODE_RELEASE = None
    assert not any("backups" in says for says in left(operator))
    assert not any("left to set up" in notice.says for notice in notices.now())
