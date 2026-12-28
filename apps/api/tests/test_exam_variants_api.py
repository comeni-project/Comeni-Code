"""A question that varies, in Studio (M8.6 spec, V6): saved, drawn for the preview, answered in
review, and kept by an AI redraft. Needs Compose's Postgres."""

import json
from typing import Any

import pytest
from code_problems import QUESTION_KITS
from django.test import Client

from code_api.accounts.models import User
from code_api.assist._context import build_messages
from code_api.assist._edits import candidate_edit, payload
from code_api.assist._refusals import DraftingError
from code_api.drafts import services as drafts
from code_api.review import services as review

PARAMS = {"length": [10, 40], "k": [3, 8]}

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]


def signed_in(user: User) -> Client:
    client = Client()
    client.force_login(user)
    return client


def varied(**overrides: Any) -> dict[str, Any]:
    return {
        "id": "count-kmers",
        "title": "How many k-mers does a read hold?",
        "stem": [{"kind": "text", "markdown": "How many {{k}}-mers in {{length}} bases?\n"}],
        "answer": {"kind": "varied", "kit": "kmer-count", "params": PARAMS, "answers": "number"},
        "rationale": "{{length}} − {{k}} + 1 = {{answer}}.",
    } | overrides


def opened(client: Client, node: str) -> str:
    made = client.post("/api/studio/drafts", {"node_id": node}, content_type="application/json")
    assert made.status_code == 201, made.content
    return str(made.json()["public_id"])


def add(client: Client, draft: str, question: dict[str, Any]) -> Any:
    return client.post(
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "add-exam-question", "question": question}},
        content_type="application/json",
    )


def test_the_kits_are_listed_for_the_builder(ada: User) -> None:
    body = signed_in(ada).get("/api/studio/question-kits").json()
    # By name: a kit is a class, registered as its module is read, so no list holds an order.
    assert [(kit["name"], kit["kind"]) for kit in body] == [
        ("graph-artifact", "choice"),
        ("kmer-count", "number"),
        ("kmer-walk", "sequence"),
    ]
    count = next(kit for kit in body if kit["name"] == "kmer-count")
    assert count["slots"] == ["length", "k"]
    assert count["example"] == {"length": [8, 20], "k": [3, 6]}
    assert set(count["params_schema"]["properties"]) == {"length", "k"}
    assert Client().get("/api/studio/question-kits").status_code == 401


def test_a_varied_question_is_saved_and_read_back(ada: User) -> None:
    client = signed_in(ada)
    draft = opened(client, "k-mers")
    saved = add(client, draft, varied())
    assert saved.status_code == 200, saved.content
    question = client.get(f"/api/studio/drafts/{draft}").json()["node"]["exam"][-1]
    assert question["answer"] == {
        "kind": "varied",
        "kit": "kmer-count",
        "params": PARAMS,
        "answers": "number",
    }
    plain = client.get(f"/api/studio/drafts/{draft}").json()["node"]["exam"][0]
    assert plain["answer"]["kind"] != "varied"


def test_the_preview_draws_the_saved_question_at_a_seed(ada: User) -> None:
    client = signed_in(ada)
    draft = opened(client, "de-bruijn-graphs")
    url = f"/api/studio/drafts/{draft}/exam/which-graph/drawn"
    one, again, two = (client.get(f"{url}?seed={seed}").json() for seed in (1, 1, 2))
    assert one == again != two
    (question,) = one["questions"]
    assert question["id"] == "which-graph"
    assert [figure["stem"] for figure in one["figures"]] == [
        o["figure"] for o in question["answer"]["options"]
    ]
    assert client.get(f"{url}?seed=x").status_code == 422
    missing = client.get(url.replace("which-graph", "nope"))
    assert (missing.status_code, missing.json()["code"]) == (404, "CA0230")


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (
            {"answer": {"kind": "varied", "kit": "sudoku", "params": {}, "answers": "number"}},
            "CS0826",
        ),
        (
            {
                "answer": {
                    "kind": "varied",
                    "kit": "kmer-count",
                    "params": {"length": [8, 20]},
                    "answers": "number",
                }
            },
            "CS0828",
        ),
        ({"rationale": "So {{size}}."}, "CS0827"),
    ],
)
def test_a_save_that_cannot_vary_is_refused_with_its_code(
    ada: User, change: dict[str, Any], code: str
) -> None:
    client = signed_in(ada)
    refused = add(client, opened(client, "k-mers"), varied(**change))
    assert refused.status_code == 422, refused.content
    assert code in [problem["code"] for problem in refused.json()["problems"]]


def test_a_reviewer_answers_the_first_drawing(ada: User, grace: User) -> None:
    draft = drafts.open_existing("de-bruijn-graphs", by=ada)
    review.submit(draft, revision=1, by=ada)
    client = signed_in(grace)
    sheet = client.get(f"/api/studio/drafts/{draft.public_id}/review").json()
    items = {item["key"]: item for item in sheet["items"]}
    asked = items["exam/which-graph"]
    assert asked["question"]["variants"]["kit"] == "graph-artifact"  # what it is drawn by
    options = asked["question"]["question"]["answer"]["options"]
    assert [o["figure"] for o in options] == [f"which-graph--{n}" for n in (1, 2, 3, 4)]
    assert [figure["stem"] for figure in asked["figures"]] == [o["figure"] for o in options]
    assert items["exam/error-bubble"]["question"]["variants"] is None
    drawn = client.get(
        f"/api/studio/drafts/{draft.public_id}/exam/which-graph/drawn?seed=0"
    ).json()["questions"][0]
    right = next(at for at, option in enumerate(drawn["answer"]["options"]) if option["right"])
    for given, graded in ((right, True), ((right + 1) % 4, False)):
        answered = review.answer(draft, "which-graph", given, by=grace)
        assert answered.right is graded
    count = client.get(
        f"/api/studio/drafts/{draft.public_id}/exam/kmers-of-a-read/drawn?seed=0"
    ).json()["questions"][0]
    assert review.answer(draft, "kmers-of-a-read", count["answer"]["value"], by=grace).right


def test_a_redraft_may_change_the_words_and_never_the_kit(ada: User) -> None:
    node, _ = drafts.node_of(drafts.open_existing("de-bruijn-graphs", by=ada))
    assert node is not None
    target = "exam/kmers-of-a-read"
    current = payload(node, target)
    reworded = candidate_edit(node, target, current | {"title": "Count the k-mers"}).run(node)
    assert next(q for q in reworded.exam if q.id == "kmers-of-a-read").title == "Count the k-mers"
    written = {"kind": "number", "value": 8}
    for answer in (written, current["answer"] | {"params": PARAMS}):
        with pytest.raises(DraftingError) as refused:
            candidate_edit(node, target, current | {"answer": answer})
        assert refused.value.code == "CA0500"


def test_a_written_question_reads_to_a_model_as_before(ada: User) -> None:
    """A score is bound to what was judged (M5.3): a key every question gained would unbind it."""
    node, _ = drafts.node_of(drafts.open_existing("tpm", by=ada))
    assert node is not None
    assert payload(node, "exam/tpm-sums-to")["answer"] == {
        "kind": "number",
        "value": 1000000,
        "unit": "",
        "tolerance": None,
    }


def test_a_review_reads_when_the_landed_question_s_kit_is_gone(
    ada: User, grace: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The draft that stops using a retired kit is the one that must be reviewable."""
    client = signed_in(ada)
    draft = opened(client, "de-bruijn-graphs")
    written = varied(
        id="kmers-of-a-read", answer={"kind": "number", "value": 6}, rationale="8 − 3 + 1 = 6."
    )
    written["stem"] = [{"kind": "text", "markdown": "How many 3-mers in 8 bases?\n"}]
    saved = client.post(
        f"/api/studio/drafts/{draft}/edits",
        {
            "revision": 1,
            "edit": {
                "kind": "update-exam-question",
                "question_id": "kmers-of-a-read",
                "question": written,
            },
        },
        content_type="application/json",
    )
    assert saved.status_code == 200, saved.content
    monkeypatch.delitem(QUESTION_KITS, "kmer-count")  # gone from the registry every reader asks
    submitted = client.post(
        f"/api/studio/drafts/{draft}/submit", {"revision": 2}, content_type="application/json"
    )
    assert submitted.status_code == 200, submitted.content
    sheet = signed_in(grace).get(f"/api/studio/drafts/{draft}/review")
    assert sheet.status_code == 200, sheet.content
    item = next(i for i in sheet.json()["items"] if i["key"] == "exam/kmers-of-a-read")
    assert item["change"] == "changed"
    assert item["before"]["question"] is None
    assert item["question"]["question"]["title"] == written["title"]


def test_a_model_is_told_how_a_varied_question_reads(ada: User) -> None:
    node, _ = drafts.node_of(drafts.open_existing("de-bruijn-graphs", by=ada))
    assert node is not None

    def asked(target: str) -> dict[str, Any]:
        sent = build_messages(
            "draft-block@1", node, target, "Reword it", [], [], payload(node, target)
        )
        return dict(json.loads(sent[1]["content"]))

    assert "{{k}}" in asked("exam/kmers-of-a-read")["varies"]
    assert "varies" not in asked("exam/error-bubble")
