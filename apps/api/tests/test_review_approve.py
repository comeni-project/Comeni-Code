"""Approve, and an operator's self-approval (M4.5 spec, M4R.2–M4R.3). Needs Compose's Postgres."""

from collections.abc import Callable

import pytest

from code_api.accounts.access import RoleTooLow
from code_api.accounts.models import User
from code_api.content import live
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, history
from code_api.review import services as review
from code_api.review.models import Verdict
from code_api.review.services import Review
from code_schema.edits import SetFields

APPROVED, CHANGES = Verdict.Given.APPROVED, Verdict.Given.CHANGES

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

Ready = Callable[[User], Draft]
TPM_KEYS: dict[str, object] = {
    "tpm-sums-to": 1000000,
    "tpm-or-count": 0,
    "twice-as-long": 0,
    "tpm-of-a": 750000,
    "tpm-steps": [
        "Count the reads on each transcript",
        "Divide each count by the transcript's effective length",
        "Add up the rates across the sample",
        "Scale each rate so the rates add up to a million",
    ],
    "tpm-unit-name": "Transcripts per million",
}


def answered_all(draft: Draft, by: User, wrong: str | None = None) -> None:
    for question_id, key in TPM_KEYS.items():
        given: object = key
        if question_id == wrong:
            assert isinstance(key, int)  # the tests make a number or a choice wrong
            given = key + 1 if key else 1
        review.answer(draft, question_id, given, by=by)


TPM_REVIEW_KEYS = [
    "node",
    "block/0",
    "block/1",
    "block/2",
    "resource/0",
    *(f"exam/{question_id}" for question_id in TPM_KEYS),
]


def approved_all(draft: Draft, by: User, wrong: str | None = None) -> None:
    """Every question answered, then every key approved, as the review screen would."""
    answered_all(draft, by, wrong)
    review.set_verdicts(
        draft,
        revision=drafts.latest(draft).number,
        verdicts=[review.Given(key, APPROVED) for key in TPM_REVIEW_KEYS],
        by=by,
    )


def test_a_reviewer_who_answered_everything_approves(ada: User, grace: User, ready: Ready) -> None:
    draft = review.submit(ready(ada), revision=2, by=ada)
    approved_all(draft, grace, wrong="twice-as-long")
    approved = review.approve(draft, revision=2, reason="", by=grace)
    assert approved.state == "approved"
    event = history(draft)[-1]
    assert (event.kind, event.by, event.revision, event.self_approved) == (
        "approved",
        grace,
        2,
        False,
    )
    assert (event.answered, event.wrong, event.blocks) == (6, 1, 11)
    decided = Review.objects.get(decision=event)  # its review is the review's (part 10, A2)
    assert decided.reviewer == grace


def test_an_authors_own_approval_is_refused(ada: User, ready: Ready) -> None:
    draft = review.submit(ready(ada), revision=2, by=ada)
    with pytest.raises(RoleTooLow):
        review.approve(draft, revision=2, reason="Mine.", by=ada)


def test_a_reviewer_who_contributed_may_not_approve(ada: User, grace: User, ready: Ready) -> None:
    draft = ready(ada)
    drafts.save(draft, based_on=2, edit=SetFields(minutes=9), by=grace)
    review.submit(draft, revision=3, by=ada)
    with pytest.raises(review.Contributor):
        review.approve(draft, revision=3, reason="", by=grace)


def test_an_operator_self_approves_only_with_a_reason(otto: User, ready: Ready) -> None:
    draft = review.submit(ready(otto), revision=2, by=otto)
    approved_all(draft, otto)
    with pytest.raises(review.NeedsReason):
        review.approve(draft, revision=2, reason=" ", by=otto)
    review.approve(draft, revision=2, reason="A team of one; reread the next morning.", by=otto)
    event = history(draft)[-1]
    assert (event.self_approved, event.reason) == (True, "A team of one; reread the next morning.")


def test_approval_waits_for_every_key(ada: User, grace: User, ready: Ready) -> None:
    draft = review.submit(ready(ada), revision=2, by=ada)
    answered_all(draft, grace)
    review.set_verdicts(
        draft,
        revision=2,
        verdicts=[review.Given(key, APPROVED) for key in TPM_REVIEW_KEYS[:-2]]
        + [review.Given("exam/tpm-steps", CHANGES, "Steps 2 and 3 overlap.")],
        by=grace,
    )
    with pytest.raises(review.NotApproved) as left:
        review.approve(draft, revision=2, reason="", by=grace)
    assert left.value.keys == ["exam/tpm-steps", "exam/tpm-unit-name"]


def test_answers_to_an_earlier_submission_do_not_count(
    ada: User, grace: User, ready: Ready
) -> None:
    draft = review.submit(ready(ada), revision=2, by=ada)
    approved_all(draft, grace)
    review.withdraw(draft, by=ada)
    drafts.save(draft, based_on=2, edit=SetFields(minutes=9), by=ada)
    review.submit(draft, revision=3, by=ada)
    with pytest.raises(review.NotSubmittedRevision):
        review.approve(draft, revision=2, reason="", by=grace)
    with pytest.raises(review.NotApproved):
        review.approve(draft, revision=3, reason="", by=grace)


def test_approval_rechecks_the_checklist(ada: User, grace: User, ready: Ready) -> None:
    from code_api.content.models import Provider

    draft = review.submit(ready(ada), revision=2, by=ada)
    answered_all(draft, grace)
    Provider.objects.update(licences=[])  # a rebuild dropped the licence the resource uses
    live.forget()
    with pytest.raises(review.ChecklistFails):
        review.approve(draft, revision=2, reason="", by=grace)


def test_an_approved_draft_cannot_be_edited_in_place(ada: User, grace: User, ready: Ready) -> None:
    draft = review.submit(ready(ada), revision=2, by=ada)
    approved_all(draft, grace)
    review.approve(draft, revision=2, reason="", by=grace)
    with pytest.raises(drafts.WrongState):
        drafts.save(draft, based_on=2, edit=SetFields(minutes=9), by=ada)


def test_a_second_approval_finds_it_approved(
    ada: User, grace: User, otto: User, ready: Ready
) -> None:
    draft = review.submit(ready(ada), revision=2, by=ada)
    approved_all(draft, grace)
    approved_all(draft, otto)
    review.approve(draft, revision=2, reason="", by=grace)
    with pytest.raises(drafts.WrongState):
        review.approve(draft, revision=2, reason="", by=otto)


def test_a_send_back_and_the_same_revision_resubmitted_needs_fresh_answers(
    ada: User, grace: User, otto: User, ready: Ready
) -> None:
    # #188: answers given before a send back do not approve the next submission.
    draft = review.submit(ready(ada), revision=2, by=ada)
    approved_all(draft, grace)
    review.approve(draft, revision=2, reason="", by=grace)
    review.send_back(draft, reason="Check the claim again.", by=otto)
    review.submit(draft, revision=2, by=ada)
    with pytest.raises(review.NotApproved):
        review.approve(draft, revision=2, reason="", by=grace)


def test_an_operator_who_contributed_may_send_it_back(otto: User, ready: Ready) -> None:
    draft = review.submit(ready(otto), revision=2, by=otto)
    assert review.send_back(draft, revision=2, reason="Not ready.", by=otto).state == "open"
