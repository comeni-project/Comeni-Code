"""Linking the GitHub App from the Settings page (settings 1, S5 to S10), against a stub GitHub.
Needs Compose's Postgres."""

import base64
import json
from collections.abc import Iterator
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.test import Client
from github_stub import PEM, REPO, Stub, serving

from code_api.accounts.models import User
from code_api.landing import services as landing
from code_api.landing._github import from_settings
from code_api.landing.models import GitHubLink, Landing

pytestmark = pytest.mark.django_db(transaction=True)
BASE = "/api/studio/github"
WHERE = "comeni-project/comeni-code-content"
ALL = {"contents": "write", "pull_requests": "write", "checks": "read", "statuses": "read"}


@pytest.fixture
def github(settings: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[Stub]:
    with serving() as (stub, app):
        settings.CODE_GITHUB_API_URL = app.api_url
        settings.CODE_CONTENT_REPOSITORY = WHERE
        settings.CODE_CONTENT_PACKAGES = None
        page = f"{app.api_url}/apps/studio"
        stub.routes[("GET", "/app")] = (200, {"slug": "studio", "html_url": page})
        installed(stub, ALL)
        trusts(stub, "# Studio\nStudio[bot]\n")
        followed: list[int] = []
        monkeypatch.setattr("code_api.landing._link.follow_main.delay", lambda: followed.append(1))
        stub.followed = followed  # type: ignore[attr-defined]
        yield stub


def installed(stub: Stub, permissions: dict[str, str], suspended: str | None = None) -> None:
    stub.routes[("GET", f"{REPO}/installation")] = (
        200,
        {"id": 456, "permissions": permissions, "suspended_at": suspended},
    )


def trusts(stub: Stub, text: str) -> None:
    held = {"content": base64.b64encode(text.encode()).decode()}
    stub.routes[("GET", f"{REPO}/contents/.github/studio-app?ref=main")] = (200, held)


@pytest.fixture
def operator(otto: User) -> Client:
    client = Client()
    client.force_login(otto)
    return client


def send(client: Client, method: str, path: str = "", body: Any = None) -> Any:
    call = getattr(client, method)
    return call(f"{BASE}{path}", body or {}, content_type="application/json")


def link(client: Client, **changed: str) -> Any:
    given = {"app_id": "123", "key": PEM, "repository": WHERE} | changed
    return send(client, "put", "", given)


def test_a_linked_app_is_the_one_that_lands(github: Stub, operator: Client) -> None:
    assert operator.get(BASE).json()["status"] == "off" and from_settings() is None
    answer = link(operator)
    assert answer.status_code == 200, answer.content
    body = answer.json()
    assert (body["status"], body["name"], body["problems"]) == ("on", "studio", [])
    github.routes[("GET", f"{REPO}/git/ref/heads/main")] = (200, {"object": {"sha": "c0ffee"}})
    client = landing.from_settings()
    assert client is not None and client.head() == "c0ffee"
    assert isinstance(landing.configured_source(), landing.GitHubSource)
    assert github.followed == [1]  # type: ignore[attr-defined]


def test_no_answer_and_no_row_holds_the_key(github: Stub, operator: Client) -> None:
    middle = PEM.splitlines()[5]
    for answer in (link(operator), operator.get(BASE), send(operator, "post", "/check")):
        assert answer.status_code == 200 and middle not in answer.content.decode()
    row = GitHubLink.objects.get()
    assert middle.encode() not in bytes(row.key_sealed)
    assert middle not in repr(row.app()) and row.fingerprint.startswith("SHA256:")


def test_a_key_github_refuses_is_not_kept(github: Stub, operator: Client) -> None:
    github.routes[("GET", "/app")] = (401, {"message": "Bad credentials"})
    answer = link(operator)
    assert (answer.status_code, answer.json()["code"]) == (422, "CA0313")
    assert "App 123" in answer.json()["detail"] and not GitHubLink.objects.exists()


@pytest.mark.parametrize(
    "changed",
    [
        {"key": "not a key"},
        {"key": ""},
        {
            "key": ec.generate_private_key(ec.SECP256R1())
            .private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
            .decode()
        },
        {"app_id": "12/../3"},
        {"repository": "content"},
        {"repository": "a/b/../../c"},
    ],
)
def test_what_is_not_an_app_is_said_without_asking_github(
    github: Stub, operator: Client, changed: dict[str, str]
) -> None:
    answer = link(operator, **changed)
    assert (answer.status_code, answer.json()["code"]) == (422, "CA0313")
    assert github.seen == []


def test_a_repository_may_be_pasted_as_its_address(
    github: Stub, operator: Client, settings: Any
) -> None:
    answer = link(operator, repository=f"{settings.CODE_GITHUB_API_URL}/{WHERE}.git")
    assert answer.json()["repository"] == WHERE


def test_an_app_that_is_not_installed_waits_and_is_not_used(github: Stub, operator: Client) -> None:
    github.routes[("GET", f"{REPO}/installation")] = (404, {"message": "Not Found"})
    body = link(operator).json()
    assert body["status"] == "waiting"
    assert body["problems"][0]["link"].endswith("/apps/studio/installations/new")
    assert from_settings() is None and github.followed == []  # type: ignore[attr-defined]
    installed(github, ALL)
    assert send(operator, "post", "/check").json()["status"] == "on"
    assert from_settings() is not None


@pytest.mark.parametrize(
    ("missing", "state", "says"),
    [
        ("contents", "waiting", "Contents: write"),
        ("pull_requests", "waiting", "Pull requests: write"),
        ("checks", "on", "Checks: read"),
    ],
)
def test_a_missing_permission_is_named(
    github: Stub, operator: Client, missing: str, state: str, says: str
) -> None:
    installed(github, {name: level for name, level in ALL.items() if name != missing})
    body = link(operator).json()
    assert body["status"] == state and says in body["problems"][0]["says"]


def test_a_suspended_app_is_not_used(github: Stub, operator: Client) -> None:
    installed(github, ALL, suspended="2026-12-31T00:00:00Z")
    assert link(operator).json()["status"] == "waiting" and from_settings() is None


def test_a_repository_that_does_not_trust_it_is_a_warning(github: Stub, operator: Client) -> None:
    trusts(github, "comeni-studio[bot]\n")  # ends as ours does, and is another
    body = link(operator).json()
    assert body["status"] == "on" and "does not trust studio[bot]" in body["problems"][0]["says"]
    del github.routes[("GET", f"{REPO}/contents/.github/studio-app?ref=main")]
    assert send(operator, "post", "/check").json()["problems"] == []


def test_github_down_changes_nothing(github: Stub, operator: Client) -> None:
    link(operator)
    github.routes[("GET", "/app")] = (503, {"message": "Down"})
    answer = send(operator, "post", "/check")
    assert (answer.status_code, answer.json()["code"]) == (502, "CA0311")
    assert operator.get(BASE).json()["status"] == "on"


def test_a_changed_site_key_asks_for_it_again(
    github: Stub, operator: Client, settings: Any
) -> None:
    link(operator)
    settings.CODE_SETTINGS_KEY = Fernet.generate_key().decode()
    body = operator.get(BASE).json()
    assert body["status"] == "waiting" and "cannot be read" in body["problems"][0]["says"]
    assert from_settings() is None


def test_the_files_app_wins(github: Stub, operator: Client, settings: Any) -> None:
    link(operator)
    with serving() as (_, app):
        settings.CODE_GITHUB_APP = app
        body = operator.get(BASE).json()
        assert (body["locked"], body["app_id"]) == (True, "123")
        for answer in (link(operator), send(operator, "delete")):
            assert (answer.status_code, answer.json()["code"]) == (409, "CA0315")


def test_it_stays_while_a_landing_is_under_way(github: Stub, operator: Client) -> None:
    link(operator)
    made = Landing.objects.create(state=Landing.State.OPEN)
    for answer in (send(operator, "delete"), link(operator, repository="ada/other")):
        assert (answer.status_code, answer.json()["code"]) == (409, "CA0316")
    assert link(operator).status_code == 200  # a new key for the same place
    Landing.objects.filter(pk=made.pk).delete()
    assert send(operator, "delete").json()["status"] == "off"


def test_only_operators_and_only_where_lessons_are_written(
    github: Stub, operator: Client, grace: User, settings: Any
) -> None:
    client = Client()
    client.force_login(grace)
    assert client.get(BASE).status_code == 403 and link(client).status_code == 403
    settings.CODE_CONTENT_PACKAGES = "files"
    assert link(operator).json()["code"] == "CA0118"


# ── A new App ──


def begin(github: Stub, client: Client, kind: str = "Organization") -> tuple[str, dict[str, Any]]:
    github.routes[("GET", "/users/comeni-project")] = (200, {"type": kind})
    answer = send(client, "post", "/new", {"repository": WHERE})
    assert answer.status_code == 200, answer.content
    return answer.json()["action"], json.loads(answer.json()["manifest"])


def come_back(client: Client, action: str, code: str = "abc") -> Any:
    [state] = parse_qs(urlsplit(action).query)["state"]
    return send(client, "post", "/made", {"code": code, "state": state})


def test_a_new_app_is_asked_for_made_and_linked(
    github: Stub, operator: Client, settings: Any
) -> None:
    settings.CODE_WEB_ORIGIN = "http://127.0.0.1:8090"
    action, manifest = begin(github, operator)
    assert urlsplit(action).path == "/organizations/comeni-project/settings/apps/new"
    assert manifest["redirect_url"] == "http://127.0.0.1:8090/studio/settings"
    assert (manifest["public"], manifest["default_permissions"]) == (False, ALL)
    github.routes[("POST", "/app-manifests/abc/conversions")] = (201, {"id": 123, "pem": PEM})
    github.routes[("GET", f"{REPO}/installation")] = (404, {"message": "Not Found"})
    body = come_back(operator, action).json()
    assert (body["status"], body["app_id"]) == ("waiting", "123")
    again = come_back(operator, action)  # a code is traded once
    assert (again.status_code, again.json()["code"]) == (409, "CA0314")


def test_a_person_makes_it_in_their_own_settings(github: Stub, operator: Client) -> None:
    action, _ = begin(github, operator, "User")
    assert urlsplit(action).path == "/settings/apps/new"


@pytest.mark.parametrize("how", ["never asked", "another state", "no such code", "a path"])
def test_an_app_nobody_here_asked_for_is_refused(github: Stub, operator: Client, how: str) -> None:
    if how == "never asked":
        answer = send(operator, "post", "/made", {"code": "abc", "state": "x"})
    else:
        action, _ = begin(github, operator)
        given = {"another state": f"{action}x", "no such code": action, "a path": action}[how]
        answer = come_back(operator, given, "../app" if how == "a path" else "abc")
    assert (answer.status_code, answer.json()["code"]) == (409, "CA0314")
    assert not GitHubLink.objects.exists()
