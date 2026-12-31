"""The Settings page's own settings (settings 1, S1 to S4, S10, S11). Needs Compose's Postgres."""

from typing import Any

import pytest
from django.test import Client

from code_api import secrets
from code_api.accounts.models import User
from code_api.config.env import Env
from code_api.installation import services as installation
from code_api.installation.services import Kept

pytestmark = pytest.mark.django_db
BASE = "/api/studio/settings"


@pytest.fixture(autouse=True)
def _nothing_in_files(settings: Any) -> None:
    settings.CODE_RUN_BY = None


@pytest.fixture
def operator(otto: User) -> Client:
    client = Client()
    client.force_login(otto)
    return client


def put(client: Client, key: str, value: str) -> Any:
    return client.put(f"{BASE}/{key}", {"value": value}, content_type="application/json")


def test_only_operators_open_it(grace: User) -> None:
    client = Client()
    client.force_login(grace)
    assert client.get(BASE).status_code == 403
    assert put(client, "site.run_by", "Me").status_code == 403


def test_a_setting_is_kept_and_read_at_once(operator: Client, otto: User) -> None:
    answer = put(operator, "site.run_by", "  Genomics Lab  ")
    assert answer.status_code == 200, answer.content
    assert answer.json()["options"][0]["value"] == "Genomics Lab"
    assert Client().get("/api/me").json()["site"]["run_by"] == "Genomics Lab"
    assert Kept.objects.get().changed_by == otto
    put(operator, "site.run_by", " ")
    assert installation.get("site.run_by") is None and not Kept.objects.exists()


def test_a_variable_wins_and_is_shown_locked(operator: Client, settings: Any) -> None:
    put(operator, "site.run_by", "Kept")
    settings.CODE_RUN_BY = "From the file"
    shown = operator.get(BASE).json()["options"][0]
    assert (shown["value"], shown["locked"]) == ("From the file", "CODE_RUN_BY")
    refused = put(operator, "site.run_by", "Another")
    assert (refused.status_code, refused.json()["code"]) == (409, "CA0124")


@pytest.mark.parametrize(
    ("key", "value", "status", "code"),
    [("site.nothing", "x", 404, "CA0123"), ("site.run_by", "x" * 301, 422, "CA0125")],
)
def test_what_cannot_be_kept(
    operator: Client, key: str, value: str, status: int, code: str
) -> None:
    answer = put(operator, key, value)
    assert (answer.status_code, answer.json()["code"]) == (status, code)


def test_a_backup_address_never_shows_its_password(operator: Client, settings: Any) -> None:
    settings.CODE_BACKUPS = "rest:https://ada:hunter2@backups.example.org/"
    page = operator.get(BASE)
    assert "hunter2" not in page.content.decode()
    assert "To another server (rest)" in page.content.decode()


def test_every_setting_names_a_variable_there_is(settings: Any) -> None:
    for option in installation.options().values():
        assert option.variable.removeprefix("CODE_").lower() in Env.model_fields
        assert hasattr(settings, option.variable)
        assert len(option.help) <= 120


def test_a_secret_is_sealed_by_the_sites_own_key(settings: Any) -> None:
    settings.CODE_SETTINGS_KEY = None
    sealed = secrets.seal("hunter2")
    assert b"hunter2" not in sealed and secrets.open_(sealed) == "hunter2"
    settings.SECRET_KEY = "another" * 10
    assert secrets.open_(sealed) is None
