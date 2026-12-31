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
from places import SALMON

from code_api.accounts.models import User
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_api.landing import services as landing
from code_api.landing._batch import watch_landings
from code_api.landing._github import Client as landing_client
from code_api.landing._github import from_settings
from code_api.landing.models import GitHubLink, Landing, LandingDraft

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
        stub.routes[("GET", f"{REPO}/git/ref/heads/main")] = (200, {"object": {"sha": "c0ffee"}})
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
        *({"repository": name} for name in ("../..", "../app", "o/..", "./x", "é/x")),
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
        assert send(operator, "post", "/check").status_code == 422  # it is asked about as well
        for answer in (link(operator), send(operator, "delete")):
            assert (answer.status_code, answer.json()["code"]) == (409, "CA0315")


def held(otto: User, state: str, where: str = WHERE, **more: Any) -> Landing:
    """A landing that holds a draft."""
    rebuild_index(SALMON, commit="c0")
    draft = drafts.open_existing("salmon", by=otto)
    Draft.objects.filter(pk=draft.pk).update(state="landing")
    made = Landing.objects.create(state=state, repository=where, pull_number=7, **more)
    LandingDraft.objects.create(landing=made, draft=draft, revision=1)
    return made


@pytest.mark.parametrize("state", ["pending", "open", "failed", "merged"])
def test_another_repository_waits_for_what_is_landing(
    github: Stub, operator: Client, otto: User, state: str
) -> None:
    """Also when the App that began it was `.env`'s, and is gone: there is no row to compare."""
    made = held(otto, state, merge_commit="abc")
    answer = link(operator, repository="ada/other")
    assert (answer.status_code, answer.json()["code"]) == (409, "CA0316")
    assert link(operator, repository=WHERE.upper()).status_code == 200  # the same one
    made.batch_entries.update(live=False)
    Landing.objects.update(state="closed" if state != "merged" else state)
    assert link(operator, repository="ada/other").status_code == 200


def test_a_leaked_key_goes_at_once_and_its_landing_waits(
    github: Stub, operator: Client, otto: User
) -> None:
    link(operator)
    made = held(otto, "open")
    where = f"/api/studio/landings/{made.public_id}"
    assert operator.get(where).json()["connected"] is True
    assert send(operator, "delete").json()["status"] == "off"
    watch_landings()
    assert operator.get(where).json()["connected"] is False
    assert Landing.objects.get().state == "open"
    closed = operator.post(f"{where}/close").json()  # or nothing could free its drafts
    assert closed["state"] == "closed" and "Closed here only" in closed["reason"]
    assert not made.batch_entries.filter(live=True).exists()


@pytest.mark.parametrize("state", ["pending", "merged"])
def test_any_landing_can_be_closed_once_its_repository_is_gone(
    github: Stub, operator: Client, otto: User, state: str
) -> None:
    """Or another repository could never be linked."""
    made = held(otto, state, "ada/gone")
    assert link(operator).status_code == 409
    assert operator.post(f"/api/studio/landings/{made.public_id}/close").status_code == 200
    assert link(operator).status_code == 200


def test_a_landing_elsewhere_is_not_read_here(github: Stub, operator: Client, otto: User) -> None:
    """Pull request 7 of this repository is another one, and it merged."""
    link(operator)
    made = held(otto, "open", "ada/other")
    github.seen.clear()
    watch_landings()
    assert github.seen == [] and Landing.objects.get(pk=made.pk).state == "open"
    Landing.objects.update(state="merged", merge_commit="abc")
    assert landing.mark_landed("c0ffee", lambda ancestor, commit: True) == 0


def test_a_check_brings_no_link_back(
    github: Stub, operator: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The App is disconnected, or replaced, while GitHub is asked about it."""
    real = landing_client.installed
    then: list[Any] = [
        lambda: send(operator, "delete"),
        lambda: link(operator, app_id="999"),
    ]
    for meanwhile, left in zip(then, ([], ["999"]), strict=True):
        link(operator)

        def slow(self: landing_client, meanwhile: Any = meanwhile) -> Any:
            monkeypatch.setattr(landing_client, "installed", real)
            meanwhile()
            return real(self)

        monkeypatch.setattr(landing_client, "installed", slow)
        send(operator, "post", "/check")
        assert list(GitHubLink.objects.values_list("app_id", flat=True)) == left


def test_a_revoked_key_is_said_and_not_used(github: Stub, operator: Client) -> None:
    link(operator)
    github.routes[("GET", "/app")] = (401, {"message": "Bad credentials"})
    body = send(operator, "post", "/check").json()
    assert body["status"] == "waiting" and "revoked" in body["problems"][0]["says"]
    assert operator.get(BASE).json() == body and from_settings() is None


def test_an_app_that_works_is_not_replaced_by_a_typing_mistake(
    github: Stub, operator: Client
) -> None:
    link(operator)
    answer = link(operator, repository="comeni-project/comeni-code-contnt")
    assert answer.status_code == 422 and "still is" in answer.json()["detail"]
    assert from_settings() is not None
    refused = send(operator, "post", "/new", {"repository": WHERE})
    assert (refused.status_code, refused.json()["code"]) == (409, "CA0317")


def test_a_repository_without_main_is_said(github: Stub, operator: Client) -> None:
    github.routes[("GET", f"{REPO}/git/ref/heads/main")] = (409, {"message": "Git is empty"})
    body = link(operator).json()
    assert body["status"] == "waiting" and "no branch main" in body["problems"][0]["says"]


def test_a_missing_permission_ends_the_look(github: Stub, operator: Client) -> None:
    """GitHub answers 403 to what the App may not read, in a private repository."""
    installed(github, {name: level for name, level in ALL.items() if name != "contents"})
    no = (403, {"message": "Resource not accessible by integration"})
    github.routes[("GET", f"{REPO}/git/ref/heads/main")] = no
    github.routes[("GET", f"{REPO}/contents/.github/studio-app?ref=main")] = no
    body = link(operator).json()
    assert body["status"] == "waiting" and len(body["problems"]) == 1
    assert body["problems"][0]["link"].endswith("/settings/apps/studio/permissions")


def test_a_check_trades_for_a_token_with_the_permissions_of_now(
    github: Stub, operator: Client
) -> None:
    link(operator)
    traded = [each for each in github.seen if each[1].endswith("/access_tokens")]
    send(operator, "post", "/check")
    after = [each for each in github.seen if each[1].endswith("/access_tokens")]
    assert len(after) == len(traded) + 1


def test_a_link_kept_from_before_is_not_used_where_packages_are_followed(
    github: Stub, operator: Client, settings: Any
) -> None:
    link(operator)
    settings.CODE_CONTENT_PACKAGES = "files"
    assert from_settings() is None
    assert isinstance(landing.configured_source(), landing.PackageSource)


def test_a_link_is_kept_when_the_broker_is_down(
    github: Stub, operator: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down() -> None:
        raise ConnectionError("no broker")

    monkeypatch.setattr("code_api.landing._link.follow_main.delay", down)
    assert link(operator).status_code == 200


def test_only_operators_open_it(github: Stub, grace: User) -> None:
    client = Client()
    client.force_login(grace)
    assert client.get(BASE).status_code == 403 and link(client).status_code == 403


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
    new = {"id": 123, "slug": "studio", "html_url": "https://github.com/apps/studio", "pem": PEM}
    github.routes[("POST", "/app-manifests/abc/conversions")] = (201, new)
    for path in ("/app", f"{REPO}/installation"):  # GitHub gives the key once: it is kept first
        github.routes[("GET", path)] = (503, {"message": "Down"})
    body = come_back(operator, action).json()
    assert (body["status"], body["app_id"]) == ("waiting", "123")
    again = come_back(operator, action)  # a code is traded once
    assert (again.status_code, again.json()["code"]) == (409, "CA0314")


def test_a_new_app_never_takes_the_place_of_one_linked_meanwhile(
    github: Stub, operator: Client
) -> None:
    action, _ = begin(github, operator)
    link(operator)
    assert come_back(operator, action).json()["code"] == "CA0317"
    assert GitHubLink.objects.get().installation_id == "456"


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
