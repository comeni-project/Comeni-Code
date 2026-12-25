"""S8, S9 and S18 through HTTP: what each route answers, whatever is behind it."""

import json
from typing import Any

import pytest
import work
from django.test import Client
from runs import ran

from code_api.accounts.models import User
from code_api.jobs.models import Job
from code_api.requests import _skeletons as skeletons
from code_api.requests.services import ContentRequest, SkeletonImport
from code_api.tracks import _connecting as connecting
from code_api.tracks.models import RouteBundle


def _made(title: str, description: str, **kwargs: object) -> ContentRequest:  # noqa: D103
    from code_api.requests.services import open_request

    return open_request(title, description, **kwargs)[0]  # type: ignore[arg-type]


pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

NO_ONE = "00000000-0000-0000-0000-000000000000"
STUB = {
    "id": "base-pairing",
    "title": "Base pairing",
    "claim": "Each base pairs with one other.",
    "region": "molecular-biology",
    "level": "introductory",
    "needs": [],
}


@pytest.fixture(autouse=True)
def _no_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(connecting, "enqueue", lambda identity: None)
    monkeypatch.setattr(skeletons, "enqueue", lambda identity: None)


def ask(user: User, method: str, path: str, body: Any = None) -> Any:
    client = Client()
    client.force_login(user)
    return client.generic(
        method,
        f"/api/studio{path}",
        data="" if body is None else json.dumps(body),
        content_type="application/json",
    )


def ok(answer: Any) -> Any:
    assert answer.status_code == 200, answer.content
    return answer.json()


def refused(answer: Any, code: str, says: str, status: int = 409) -> None:
    assert (answer.status_code, answer.json()["code"]) == (status, code), answer.content
    assert says in answer.json()["detail"]


# ── Implementing (S8) ─────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def accepted(ada: User) -> ContentRequest:
    item = _made("Base pairing", "Which base pairs with which?")
    return work.decide(item.public_id, "accept", expected_version=1, by=ada)


START = {
    "node_id": "base-pairing",
    "claim": "Each base pairs with one other.",
    "region": "molecular-biology",
    "minutes": 10,
}


def test_a_request_is_assigned_started_and_followed(
    ada: User, grace: User, accepted: ContentRequest
) -> None:
    item = {"identity": str(accepted.public_id), "version": 2}
    [row] = ok(
        ask(ada, "POST", "/implementing/assign", {"items": [item], "assignee": str(ada.public_id)})
    )
    assert (row["stage"], row["assignee_id"], row["draft_id"]) == (
        "accepted",
        str(ada.public_id),
        None,
    )
    item["version"] = row["version"]
    reviewer = {"items": [item], "assignee": str(grace.public_id), "role": "reviewer"}
    [row] = ok(ask(ada, "POST", "/implementing/assign", reviewer))
    assert row["reviewer_id"] == str(grace.public_id)

    path = f"/implementing/{accepted.public_id}/start"
    started = ok(ask(ada, "POST", path, {**START, "version": row["version"]}))
    assert (started["stage"], started["node_id"]) == ("writing", "base-pairing")
    assert [each["public_id"] for each in ok(ask(ada, "GET", "/implementing"))] == [
        str(accepted.public_id)
    ]
    team = {each["public_id"]: each for each in ok(ask(ada, "GET", "/implementing/team"))}
    assert (team[str(ada.public_id)]["writing"], team[str(ada.public_id)]["can_review"]) == (
        1,
        False,
    )
    assert team[str(grace.public_id)]["can_review"]


def test_what_implementing_refuses(ada: User, accepted: ContentRequest) -> None:
    item = {"identity": str(accepted.public_id), "version": 2}
    path = f"/implementing/{accepted.public_id}/start"
    refused(
        ask(ada, "POST", "/implementing/assign", {"items": [item, item]}), "CA0600", "each request"
    )
    stale = {**item, "version": 1}
    refused(ask(ada, "POST", "/implementing/assign", {"items": [stale]}), "CA0600", "changed")
    refused(
        ask(ada, "POST", path, {**START, "version": 2, "node_id": "tpm"}),
        "CA0207",
        "already a node",
    )
    refused(
        ask(ada, "POST", path, {**START, "version": 2, "region": "nowhere"}),
        "CA0208",
        "would not validate",
        status=422,
    )
    gone = f"/implementing/{NO_ONE}/start"
    refused(ask(ada, "POST", gone, {**START, "version": 2}), "CA0600", "No request", status=404)


# ── Tracks (S9) ───────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def bundle() -> RouteBundle:
    made = connecting.request(["dna-and-genes"])
    made.connecting_texts.update(text="What comes next, and why.", state="ready")
    ran(made.job_id, Job.State.SUCCEEDED)
    return RouteBundle.objects.get(pk=made.pk)


def test_every_text_is_reviewed_before_a_track_is_published(
    grace: User, otto: User, bundle: RouteBundle
) -> None:
    at = f"/tracks/{bundle.public_id}"
    assert [each["state"] for each in ok(ask(grace, "GET", "/tracks"))] == ["ready"]
    refused(ask(grace, "POST", f"{at}/publish", {"name": "DNA first"}), "CA0600", "")
    shown = ok(ask(grace, "GET", at))
    assert shown["eligible"] is False and shown["history"] == []

    texts = shown["bundle"]["texts"]
    first, *others = texts
    assert others
    edited = {"key": first["key"], "version": first["version"], "action": "edit", "text": "Better."}
    shown = ok(ask(grace, "POST", f"{at}/review", edited))
    assert (
        next(t for t in shown["bundle"]["texts"] if t["key"] == first["key"])["text"] == "Better."
    )
    refused(ask(grace, "POST", f"{at}/review", edited), "CA0600", "")  # a version already passed

    # Nobody approves what they wrote, so another reviewer passes the edited one.
    for by, texts in ((grace, others), (otto, [{**first, "version": first["version"] + 1}])):
        for text in texts:
            approve = {"key": text["key"], "version": text["version"], "action": "approve"}
            shown = ok(ask(by, "POST", f"{at}/review", {**approve, "note": "Reads well."}))
    assert shown["eligible"]
    assert {event["action"] for event in shown["history"]} == {"edit", "approve"}
    track = ok(ask(grace, "POST", f"{at}/publish", {"name": "DNA first"}))
    listed = Client().get("/api/explore").json()["tracks"]
    assert [(each["name"], each["public_id"]) for each in listed] == [
        ("DNA first", track["public_id"])
    ]


def test_a_refresh_asks_again_and_a_lost_goal_says_so(grace: User, bundle: RouteBundle) -> None:
    at = f"/tracks/{bundle.public_id}/refresh"
    assert ok(ask(grace, "POST", at))["bundle"]["public_id"] == str(bundle.public_id)
    RouteBundle.objects.filter(pk=bundle.pk).update(
        snapshot={**bundle.snapshot, "goals": ["no-such-node"]}
    )
    refused(ask(grace, "POST", at), "CA0602", "no longer in the index", status=404)


def test_tracks_are_for_reviewers_and_a_missing_one_is_refused(ada: User, grace: User) -> None:
    refused(ask(ada, "GET", "/tracks"), "CA0102", "", status=403)
    refused(ask(grace, "GET", f"/tracks/{NO_ONE}"), "CA0602", "", status=404)


# ── Skeletons (S18) ───────────────────────────────────────────────────────────────────────────────

SOURCE = {
    "kind": "openstax",
    "url": "https://openstax.org/books/biology-2e/pages/14-introduction",
    "version": "2e",
    "licence": "CC BY 4.0",
    "outline": "14.1 Base pairing",
    "rights": True,
}


def test_an_outline_becomes_requests_by_hand(ada: User) -> None:
    made = ok(ask(ada, "POST", "/skeletons", SOURCE))
    at = f"/skeletons/{made['public_id']}"
    assert (made["state"], made["result"]) == ("queued", None)
    row = SkeletonImport.objects.get(public_id=made["public_id"])
    SkeletonImport.objects.filter(pk=row.pk).update(result={"stubs": [STUB]})
    Job.objects.filter(pk=row.job_id).update(state=Job.State.SUCCEEDED)
    ready = ok(ask(ada, "GET", at))
    assert [stub["id"] for stub in ready["result"]["stubs"]] == ["base-pairing"]
    assert [each["public_id"] for each in ok(ask(ada, "GET", "/skeletons"))] == [made["public_id"]]

    mapping = {"base-pairing": {"action": "new", "target": ""}}
    sent = ok(
        ask(
            ada,
            "POST",
            f"{at}/send",
            {"version": ready["version"], "mappings": mapping, "note": "Ch. 14"},
        )
    )
    assert set(sent["sent"]) == {"base-pairing"}
    assert ContentRequest.objects.get().title == "Base pairing"


def test_what_skeletons_refuse(ada: User) -> None:
    refused(ask(ada, "POST", "/skeletons", {**SOURCE, "rights": False}), "CA0603", "")
    refused(
        ask(ada, "POST", "/skeletons", {**SOURCE, "url": "https://www.khanacademy.org/x"}),
        "CA0603",
        "",
    )
    refused(ask(ada, "GET", f"/skeletons/{NO_ONE}"), "CA0603", "No skeleton", status=404)
    many = {f"stub-{n}": {"action": "new", "target": ""} for n in range(21)}
    body = {"version": 1, "mappings": many, "note": "x"}
    refused(
        ask(ada, "POST", f"/skeletons/{NO_ONE}/send", body), "CA0603", "No skeleton", status=404
    )
    made = ok(ask(ada, "POST", "/skeletons", SOURCE))
    refused(ask(ada, "POST", f"/skeletons/{made['public_id']}/send", body), "CA0603", "at most 20")
