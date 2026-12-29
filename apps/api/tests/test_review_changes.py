"""What a block was before the draft (M4.9b spec, M4RS.2). Needs Compose's Postgres."""

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest
from changed import both
from django.test import Client
from logged import record

from code_api.accounts.models import User
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, DraftEvent
from code_api.review import services as review
from code_schema import CalloutBlock, Level, TextBlock
from code_schema.edits import InsertBlock, UpdateBlock, UpdateExamQuestion
from code_schema.node import NodeFields

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

Ready = Callable[[User], Draft]
CAVEAT = CalloutBlock(callout="caveat", title="Mind the length", markdown="Short ones vary more.\n")


def items(draft: Draft, by: User) -> dict[str, dict[str, Any]]:
    client = Client()
    client.force_login(by)
    response = client.get(f"/api/studio/drafts/{draft.public_id}/review")
    assert response.status_code == 200, response.content
    return {i["key"]: i for i in response.json()["items"]}


def test_against_the_live_node(ada: User, grace: User, ready: Ready) -> None:
    draft = ready(ada)
    drafts.save(
        draft,
        based_on=2,
        edit=both(
            UpdateBlock(at=0, block=TextBlock(markdown="Shorter.\n")),
            InsertBlock(at=1, block=CAVEAT),
        ),
        by=ada,
    )
    review.submit(draft, revision=3, by=ada)
    shown = items(draft, grace)
    assert {k: i["change"] for k, i in shown.items() if not k.startswith("exam/")} == {
        "node": "same",
        "block/0": "changed",
        "block/1": "new",
        "block/2": "same",
        "block/3": "same",
        "resource/0": "new",
    }
    assert shown["block/0"]["before"]["block"]["markdown"].startswith("A long transcript")
    assert shown["block/2"]["before"] is None  # only a changed key carries its before
    assert shown["exam/tpm-of-a"]["change"] == "same"


def test_a_new_node_is_new_throughout(ada: User, grace: User) -> None:
    draft = drafts.open_new(
        "bubbles",
        NodeFields(
            title="Bubbles",
            claim="A claim.",
            region="algorithms",
            level=Level.INTRODUCTORY,
            minutes=10,
        ),
        by=ada,
    )
    Draft.objects.filter(pk=draft.pk).update(state="submitted")
    record(draft, DraftEvent.Kind.SUBMITTED, by=ada, revision=1)
    assert {i["change"] for i in items(draft, grace).values()} == {"new"}


def test_a_questions_before_hides_its_key_until_answered(
    ada: User, grace: User, ready: Ready
) -> None:
    # Review Focus 2.
    draft = ready(ada)
    node, _ = drafts.node_of(draft)
    assert node is not None
    old = next(q for q in node.exam if q.id == "tpm-of-a")
    drafts.save(
        draft,
        based_on=2,
        edit=UpdateExamQuestion(
            question_id="tpm-of-a", question=replace(old, title="TPM of A, again")
        ),
        by=ada,
    )
    review.submit(draft, revision=3, by=ada)
    before = items(draft, grace)["exam/tpm-of-a"]
    assert before["change"] == "changed"
    assert before["before"]["question"]["question"]["answer"]["value"] == 0  # hidden
    assert before["question"]["question"]["answer"]["value"] == 0
    review.answer(draft, "tpm-of-a", 750000, by=grace)
    after = items(draft, grace)["exam/tpm-of-a"]
    assert after["before"]["question"]["question"]["answer"]["value"] == 750000
