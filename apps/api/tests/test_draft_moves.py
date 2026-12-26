"""A draft's state has one writer: its table of moves (part 10 spec, A4)."""

from typing import Any

import pytest

from code_api.drafts import services as drafts
from code_api.drafts.services import MOVES, Draft, DraftEvent

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

State = Draft.State


def opened(ada: Any) -> Draft:
    return drafts.open_existing("tpm", by=ada)


def placed(draft: Draft, state: str) -> Draft:
    Draft.objects.filter(pk=draft.pk).update(state=state)
    draft.refresh_from_db()
    return draft


@pytest.mark.parametrize("move", sorted(set(MOVES) - {"open"}))
def test_each_move_starts_only_from_its_states(ada: Any, move: str) -> None:
    rule = MOVES[move]
    wrong = next(
        s
        for s in (State.OPEN, State.SUBMITTED, State.APPROVED, State.LANDED)
        if s not in rule.starts
    )
    draft = placed(opened(ada), wrong)
    with pytest.raises(drafts.WrongState), drafts.moving(draft, move):
        pass


def test_a_discarded_draft_is_refused_first(ada: Any) -> None:
    draft = placed(opened(ada), State.DISCARDED)
    with pytest.raises(drafts.Discarded), drafts.moving(draft, "submit"):
        pass


def test_done_writes_the_state_and_its_event_together(ada: Any) -> None:
    draft = opened(ada)
    with drafts.moving(draft, "submit") as move:
        event = move.done(by=ada)
    draft.refresh_from_db()
    assert draft.state == MOVES["submit"].leaves == State.SUBMITTED
    assert (event.kind, event.revision) == (MOVES["submit"].logs, 1)


def test_leaving_without_done_raises_and_writes_nothing(ada: Any) -> None:
    draft = opened(ada)
    with pytest.raises(drafts.MoveNotDone), drafts.moving(draft, "submit"):
        pass
    draft.refresh_from_db()
    assert draft.state == State.OPEN
    assert list(draft.events.values_list("kind", flat=True)) == [DraftEvent.Kind.OPENED]


def test_unapprove_logs_a_send_back(ada: Any) -> None:
    draft = placed(opened(ada), State.APPROVED)
    with drafts.moving(draft, "send_back", "unapprove") as move:
        assert move.name == "unapprove"
        event = move.done(by=ada, reason="Not yet.")
    assert event.kind == DraftEvent.Kind.SENT_BACK


def test_one_of_two_moves_is_refused_with_both_states(ada: Any) -> None:
    """Today's sentence: the step needs the draft submitted or approved."""
    draft = opened(ada)
    refused = pytest.raises(drafts.WrongState, match="submitted or approved")
    with refused, drafts.moving(draft, "send_back", "unapprove"):
        pass


def test_replay_of_every_event_gives_its_state() -> None:
    for rule in MOVES.values():
        assert drafts.AFTER[rule.logs] in {
            rule.leaves,
            *[r.leaves for r in MOVES.values() if r.logs == rule.logs],
        }


def test_moving_all_locks_and_moves_each(ada: Any, grace: Any) -> None:
    first = placed(opened(ada), State.APPROVED)
    second = placed(drafts.open_existing("salmon", by=grace), State.APPROVED)
    with drafts.moving_all([second, first], "landed") as moves:
        for move in moves:
            move.done(by=None, revision=1, reason="in the index")
    assert {d.state for d in Draft.objects.filter(pk__in=[first.pk, second.pk])} == {State.LANDED}


def test_a_move_reads_only_the_latest_revision(ada: Any, ready: Any) -> None:
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    draft = ready(ada)
    with CaptureQueriesContext(connection) as seen, drafts.moving(draft, "submit") as move:
        event = move.done(by=ada)
    assert event.revision == 2
    read = [q["sql"] for q in seen.captured_queries if "drafts_revision" in q["sql"]]
    assert read and all("LIMIT 1" in sql for sql in read), read


def test_several_moves_leave_the_callers_drafts_moved_without_reading_them_again(
    ada: Any,
) -> None:
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    first, second = opened(ada), drafts.open_existing("salmon", by=ada)
    with (
        CaptureQueriesContext(connection) as seen,
        drafts.moving_all([first, second], "submit") as moves,
    ):
        for move in moves:
            move.done(by=ada)
    assert (first.state, second.state) == (State.SUBMITTED, State.SUBMITTED)
    reread = [
        q["sql"]
        for q in seen.captured_queries
        if q["sql"].startswith('SELECT "drafts_draft"."id", "drafts_draft"."state"')
    ]
    assert reread == []


def test_several_moves_refuse_a_draft_that_is_gone(ada: Any) -> None:
    first, gone = opened(ada), drafts.open_existing("salmon", by=ada)
    Draft.objects.filter(pk=gone.pk).delete()
    with pytest.raises(drafts.NoSuchDraft), drafts.moving_all([first, gone], "submit"):
        pass
