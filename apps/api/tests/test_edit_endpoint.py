"""One endpoint takes an edit, the command itself (part 7 spec, E4).

`POST /api/studio/drafts/{id}/edits` with `{revision, edit}`: the edit is read by its `kind` as the
content format's own class, so the request, the domain and the web's type are one. Needs Compose's
Postgres.
"""

import json
from typing import Any
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.codec import as_json
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, Revision
from code_schema.edits import Edit

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

NODE = "de-bruijn-graphs"
IMAGE = "kmers-in-a-row.png"
CALLOUT = {"kind": "callout", "title": "Note", "markdown": "New.\n", "callout": "caveat"}
RECORD = {
    "file": IMAGE,
    "alt": "Squares in a row.",
    "author": "Comeni Code",
    "source": "own work",
    "licence": "CC BY 4.0",
}


def _sent(draft: Draft) -> dict[str, dict[str, Any]]:
    """One edit of each kind a client sends, for this node as it is."""
    node, _ = drafts.node_of(draft)
    assert node is not None
    exam = as_json(node.exam[0])
    figure = next(f for f in node.figures if f.stem == "read-tiling")
    return {
        "set-fields": {"title": "Graphs of k-mers"},
        "set-links": {"link_kind": "related", "links": []},
        "set-resources": {"resources": []},
        "insert-block": {"at": 0, "block": CALLOUT},
        "update-block": {"at": 0, "block": {"kind": "text", "markdown": "Said.\n"}},
        "move-block": {"at": 0, "to": 2},
        "delete-block": {"at": 0},
        "add-exam-question": {"question": exam | {"id": "another-one"}},
        "update-exam-question": {"question_id": exam["id"], "question": exam | {"title": "New"}},
        "delete-exam-question": {"question_id": node.exam[-1].id},
        "add-figure": {"at": 0, "caption": "Another.", "text": figure.text},
        "set-figure": {"stem": figure.stem, "text": figure.text},
        "remove-figure": {"stem": "read-tiling"},
        "set-problem": {"text": node.problem.text if node.problem else ""},
        "remove-problem": {},
        "set-image-record": {"record": RECORD},
        "remove-image": {"file": IMAGE},
    }


@pytest.fixture
def client() -> Client:
    client = Client()
    client.force_login(User.objects.create_user("ada@example.org", role=Role.AUTHOR))
    return client


def opened(client: Client) -> str:
    response = client.post("/api/studio/drafts", {"node_id": NODE}, content_type="application/json")
    assert response.status_code == 201, response.content
    return str(response.json()["public_id"])


def edit(client: Client, draft: str, body: dict[str, Any]) -> Any:
    return client.post(f"/api/studio/drafts/{draft}/edits", body, content_type="application/json")


def test_every_kind_a_client_sends_has_a_case(client: Client) -> None:
    sent = _sent(Draft.objects.get(public_id=opened(client)))
    assert set(sent) == set(Edit.KINDS) - {"add-image"}


@pytest.mark.parametrize(
    "kind",
    sorted(set(Edit.KINDS) - {"add-image"}),  # an image comes with its file, by its own route
)
def test_each_kind_saves_one_revision(client: Client, kind: str) -> None:
    draft = opened(client)
    fields = _sent(Draft.objects.get(public_id=draft))[kind]
    response = edit(client, draft, {"revision": 1, "edit": {"kind": kind, **fields}})
    assert response.status_code == 200, response.content
    revision = Revision.objects.filter(draft__public_id=draft).order_by("-number").first()
    assert revision is not None and revision.number == 2
    assert revision.change and not revision.change.startswith("kept AI")


def test_the_change_line_is_the_edit_s_own(client: Client) -> None:
    draft = opened(client)
    edit(client, draft, {"revision": 1, "edit": {"kind": "delete-block", "at": 3}})
    assert drafts.latest(Draft.objects.get(public_id=draft)).change == "deleted block 3"


def test_an_unknown_kind_is_ca0013(client: Client) -> None:
    response = edit(client, opened(client), {"revision": 1, "edit": {"kind": "set-everything"}})
    assert response.status_code == 422 and response.json()["code"] == "CA0013"


def test_an_extra_field_is_ca0013(client: Client) -> None:
    body = {"revision": 1, "edit": {"kind": "delete-block", "at": 0, "also": 1}}
    response = edit(client, opened(client), body)
    assert response.status_code == 422 and response.json()["code"] == "CA0013"


def test_an_extra_field_inside_a_record_is_ca0013(client: Client) -> None:
    # #579: a key a block does not have was dropped silently; it is refused as a top-level one is.
    block = {**CALLOUT, "colour": "red"}
    body = {"revision": 1, "edit": {"kind": "insert-block", "at": 0, "block": block}}
    response = edit(client, opened(client), body)
    assert response.status_code == 422 and response.json()["code"] == "CA0013"


def test_a_stale_revision_is_ca0203(client: Client) -> None:
    response = edit(
        client, opened(client), {"revision": 7, "edit": {"kind": "delete-block", "at": 0}}
    )
    assert response.status_code == 409 and response.json()["code"] == "CA0203"


def test_removing_an_image_drops_its_file(client: Client) -> None:
    draft = opened(client)
    assert IMAGE in drafts.latest(Draft.objects.get(public_id=draft)).images
    response = edit(client, draft, {"revision": 1, "edit": {"kind": "remove-image", "file": IMAGE}})
    assert response.status_code == 200, response.content
    assert IMAGE not in drafts.latest(Draft.objects.get(public_id=draft)).images


def test_a_recorded_image_keeps_its_file(client: Client) -> None:
    draft = opened(client)
    body = {"revision": 1, "edit": {"kind": "set-image-record", "record": RECORD}}
    assert edit(client, draft, body).status_code == 200
    assert IMAGE in drafts.latest(Draft.objects.get(public_id=draft)).images


def test_the_old_edit_routes_are_gone(client: Client) -> None:
    draft = opened(client)
    response = client.patch(
        f"/api/studio/drafts/{draft}/fields",
        {"revision": 1, "title": "T"},
        content_type="application/json",
    )
    assert response.status_code in (404, 405)


def test_a_proposal_with_an_edit_that_places_no_figure_is_ca0228(client: Client) -> None:
    proposal = {"proposal_id": str(uuid4()), "copy_digest": "a" * 64, "resolutions": {}}
    body = {"revision": 1, "edit": {"kind": "delete-block", "at": 0}, "proposal": proposal}
    answer = edit(client, opened(client), body)
    assert (answer.status_code, answer.json()["code"]) == (422, "CA0228")


def test_an_upload_with_an_edit_that_places_no_image_is_ca0229(client: Client) -> None:
    draft = opened(client)
    sent = json.dumps({"revision": 1, "edit": {"kind": "delete-block", "at": 0}})
    form = {"body": sent, "upload": SimpleUploadedFile("a.png", b"\x89PNG\r\n\x1a\n")}
    answer = client.post(f"/api/studio/drafts/{draft}/images", form)
    assert (answer.status_code, answer.json()["code"]) == (422, "CA0229")


@pytest.mark.parametrize(
    "body",
    [
        "{not json",
        json.dumps({"revision": 1, "edit": {"kind": "nope"}}),
        json.dumps(
            {"revision": 1, "edit": {**{"kind": "set-image-record"}, "record": RECORD, "x": 1}}
        ),
    ],
    ids=["not-json", "unknown-kind", "extra-field"],
)
def test_an_upload_whose_body_does_not_read_is_ca0013(client: Client, body: str) -> None:
    draft = opened(client)
    form = {"body": body, "upload": SimpleUploadedFile("a.png", b"\x89PNG\r\n\x1a\n")}
    answer = client.post(f"/api/studio/drafts/{draft}/images", form)
    assert (answer.status_code, answer.json()["code"]) == (422, "CA0013")
    assert answer.json()["detail"]


def test_removing_an_image_the_draft_does_not_hold_is_refused(client: Client) -> None:
    draft = opened(client)
    answer = edit(
        client, draft, {"revision": 1, "edit": {"kind": "remove-image", "file": "nope.png"}}
    )
    assert (answer.status_code, answer.json()["code"]) == (422, "CA0205")
    assert "nope.png" in answer.json()["detail"]
    assert drafts.latest(Draft.objects.get(public_id=draft)).number == 1
