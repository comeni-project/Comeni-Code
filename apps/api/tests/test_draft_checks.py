"""Verify against the graph, and M4's checklist (M4.4 spec, M4W.5). Needs Compose's Postgres.

The last test is #122's own check: a new node built only through the API writes files that
`code-schema validate` accepts beside the content it joins.
"""

import shutil
from pathlib import Path
from typing import Any

import pytest
from django.test import Client
from places import SALMON

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content import live
from code_schema import NodeFiles, read_content

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]


@pytest.fixture
def client() -> Client:
    client = Client()
    client.force_login(User.objects.create_user("ada@example.org", role=Role.AUTHOR))
    return client


def call(client: Client, method: str, url: str, body: dict[str, Any] | None = None) -> Any:
    response = getattr(client, method)(url, body or {}, content_type="application/json")
    return response


def opened(client: Client, body: dict[str, Any]) -> str:
    response = call(client, "post", "/api/studio/drafts", body)
    assert response.status_code == 201, response.content
    return str(response.json()["public_id"])


RESOURCE = {
    "kind": "reading",
    "provider": "openstax",
    "url": "https://openstax.org/books/biology-2e/pages/17-1",
    "video": "",
    "part": "",
    "covers": "How fragments are read from transcripts.",
    "licence": "CC BY 4.0",
    "display": "link",
    "level": "foundations",
}


def exam_question(n: int) -> dict[str, Any]:
    return {
        "id": f"rate-{n}",
        "title": f"Reads at {n * 10} per kilobase",
        "stem": [
            {
                "kind": "text",
                "markdown": f"At {n * 10} reads per kilobase, "
                "how many reads does a 2 kb transcript collect?\n",
            }
        ],
        "answer": {"kind": "number", "value": n * 20},
        "rationale": "Reads scale with length at a fixed rate.",
    }


def test_an_untouched_draft_verifies_clean(client: Client) -> None:
    draft = opened(client, {"node_id": "tpm"})
    body = call(client, "get", f"/api/studio/drafts/{draft}/verify").json()
    assert body["clean"] is True
    assert [p["code"] for p in body["problems"]] == ["CS0340"]  # TPM has no try question


def test_a_link_to_a_node_nowhere_is_reported(client: Client) -> None:
    draft = opened(client, {"node_id": "tpm"})
    links = [{"node": "no-such-node", "reason": "A reason for the test."}]
    saved = call(
        client,
        "post",
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "set-links", "link_kind": "needs", "links": links}},
    )
    assert saved.status_code == 200, saved.content
    body = call(client, "get", f"/api/studio/drafts/{draft}/verify").json()
    assert body["clean"] is False
    assert any("no-such-node" in problem["text"] for problem in body["problems"])


def test_a_needs_cycle_the_draft_makes_is_reported(client: Client) -> None:
    # salmon needs tpm; a draft of tpm that needs salmon closes the ring.
    draft = opened(client, {"node_id": "tpm"})
    current = call(client, "get", f"/api/studio/drafts/{draft}").json()["node"]["needs"]
    links = [*current, {"node": "salmon", "reason": "A reason that closes a ring."}]
    call(
        client,
        "post",
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "set-links", "link_kind": "needs", "links": links}},
    )
    body = call(client, "get", f"/api/studio/drafts/{draft}/verify").json()
    assert body["clean"] is False
    assert any(
        "cycle" in problem["text"] or "ring" in problem["text"] for problem in body["problems"]
    )


def test_the_checklist_wants_four_exam_questions(client: Client) -> None:
    draft = opened(client, {"node_id": "tpm"})
    call(
        client,
        "post",
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "set-resources", "resources": [RESOURCE]}},
    )
    # TPM's pool holds six since M4.8c: three go, leaving three.
    for revision, question in enumerate(("tpm-of-a", "tpm-steps", "tpm-unit-name"), start=2):
        call(
            client,
            "post",
            f"/api/studio/drafts/{draft}/edits",
            {
                "revision": revision,
                "edit": {"kind": "delete-exam-question", "question_id": question},
            },
        )
    three = call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()
    assert three["passed"] is False
    (failed,) = [item for item in three["items"] if not item["passed"]]
    assert failed["rule"] == "four exam questions"
    added = call(
        client,
        "post",
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 5, "edit": {"kind": "add-exam-question", "question": exam_question(1)}},
    )
    assert added.status_code == 200, added.content
    four = call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()
    assert four["passed"] is True


def test_the_checklist_wants_a_resource_and_a_clean_verify(client: Client) -> None:
    draft = opened(client, {"node_id": "graphs"})  # no resources, no exam pool
    body = call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()
    assert {item["rule"]: item["passed"] for item in body["items"]} == {
        "verifies clean": True,
        "a level": True,
        "a resource": False,
        "four exam questions": False,
    }


def test_a_new_node_built_only_through_the_api_validates_beside_the_content(
    client: Client, tmp_path: Path
) -> None:
    new = {
        "node_id": "effective-length",
        "new": {
            "title": "Effective length",
            "claim": "A transcript's effective length counts where a fragment can start on it.",
            "region": "transcriptomics",
            "level": "intermediate",
            "minutes": 8,
        },
    }
    draft = opened(client, new)
    revision = 1
    steps: list[dict[str, Any]] = [
        {
            "kind": "set-links",
            "link_kind": "needs",
            "links": [{"node": "tpm", "reason": "Effective length is what TPM divides by."}],
        },
        {
            "kind": "set-resources",
            "resources": [
                {
                    "kind": "reading",
                    "provider": "openstax",
                    "url": "https://openstax.org/books/biology-2e/pages/17-1",
                    "video": "",
                    "part": "",
                    "covers": "How fragments are read from transcripts.",
                    "licence": "CC BY 4.0",
                    "display": "link",
                    "level": "foundations",
                }
            ],
        },
        {
            "kind": "insert-block",
            "at": 1,
            "block": {"kind": "text", "markdown": "\nA fragment starts anywhere it fits.\n"},
        },
    ]
    steps += [{"kind": "add-exam-question", "question": exam_question(n)} for n in range(1, 5)]
    for step in steps:
        body = {"revision": revision, "edit": step}
        response = call(client, "post", f"/api/studio/drafts/{draft}/edits", body)
        assert response.status_code == 200, (step["kind"], response.content)
        revision += 1
    assert call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()["passed"] is True

    files = call(client, "get", f"/api/studio/drafts/{draft}/revisions/{revision}").json()
    root = tmp_path / "content"
    shutil.copytree(SALMON, root)
    folder = root / "transcriptomics" / "effective-length"
    NodeFiles(files["texts"]).write(folder)
    content = read_content(root)
    assert [str(problem) for problem in content.problems] == []
    assert len(content.nodes["effective-length"].exam) == 4


def test_verify_on_a_draft_that_no_longer_parses_lists_its_problems(client: Client) -> None:
    from code_api.content.models import Provider

    draft = opened(client, {"node_id": "de-bruijn-graphs"})
    Provider.objects.update(licences=[])
    live.forget()
    body = call(client, "get", f"/api/studio/drafts/{draft}/verify").json()
    assert body["clean"] is False and body["problems"]
    assert call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()["passed"] is False


def test_a_discarded_draft_is_not_checked(client: Client) -> None:
    draft = opened(client, {"node_id": "tpm"})
    client.post(f"/api/studio/drafts/{draft}/discard")
    for check in ("verify", "checklist"):
        response = call(client, "get", f"/api/studio/drafts/{draft}/{check}")
        assert (response.status_code, response.json()["code"]) == (404, "CA0201")


def test_the_checklist_carries_verifys_problems(client: Client) -> None:
    # One request for the workbench's Checks (M4K.6): the items and the problems behind them.
    draft = opened(client, {"node_id": "tpm"})
    links = [{"node": "no-such-node", "reason": "A reason for the test."}]
    call(
        client,
        "post",
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "set-links", "link_kind": "needs", "links": links}},
    )
    body = call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()
    verified = call(client, "get", f"/api/studio/drafts/{draft}/verify").json()
    assert body["problems"] == verified["problems"]
    assert any("no-such-node" in problem["text"] for problem in body["problems"])


def _checks_of(body: dict[str, Any], question_id: str) -> list[dict[str, Any]]:
    return next(q["items"] for q in body["questions"] if q["id"] == question_id)


def test_each_exam_question_has_its_checks(client: Client) -> None:
    draft = opened(client, {"node_id": "tpm"})
    body = call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()
    pool = call(client, "get", f"/api/studio/drafts/{draft}").json()["node"]["exam"]
    assert [q["id"] for q in body["questions"]] == [q["id"] for q in pool]
    choice = next(q for q in pool if q["answer"]["kind"] == "choice")
    assert "One right option of three to five" in [
        item["rule"] for item in _checks_of(body, choice["id"])
    ]
    number = next(q for q in pool if q["answer"]["kind"] == "number")
    assert "One right option of three to five" not in [
        item["rule"] for item in _checks_of(body, number["id"])
    ]


def test_a_warning_fails_one_item_of_one_question(client: Client) -> None:
    draft = opened(client, {"node_id": "tpm"})
    far = exam_question(1) | {"level": "advanced"}  # TPM is introductory: two steps (CS0814)
    added = call(
        client,
        "post",
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "add-exam-question", "question": far}},
    )
    assert added.status_code == 200, added.content
    body = call(client, "get", f"/api/studio/drafts/{draft}/checklist").json()
    failed = [
        (question["id"], item["rule"])
        for question in body["questions"]
        for item in question["items"]
        if not item["passed"]
    ]
    assert failed == [(far["id"], "Level within one step of the node's")]
    (item,) = [i for i in _checks_of(body, far["id"]) if not i["passed"]]
    assert "advanced" in item["detail"]


def test_verify_advises_cs0340_on_a_node_with_no_try_questions(client: Client) -> None:
    # TPM holds no try question (M8.2 D6): a warning, so the draft is still clean.
    draft = opened(client, {"node_id": "tpm"})
    body = call(client, "get", f"/api/studio/drafts/{draft}/verify").json()
    assert body["clean"] is True
    assert [(p["file"], p["line"], p["code"]) for p in body["problems"]] == [
        ("transcriptomics/tpm/node.yaml", 1, "CS0340")
    ]


def test_a_node_with_try_questions_is_not_advised(client: Client) -> None:
    draft = opened(client, {"node_id": "de-bruijn-graphs"})
    body = call(client, "get", f"/api/studio/drafts/{draft}/verify").json()
    assert "CS0340" not in [p["code"] for p in body["problems"]]
