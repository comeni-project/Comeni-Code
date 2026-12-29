"""A request's state is written only by a move of its table (states and writers spec, S1)."""

from dataclasses import fields

import pytest

from code_api.accounts.services import User
from code_api.requests._moves import MOVES, Change, decided
from code_api.requests.services import ContentRequest, RequestAction, RequestState, open_request

pytestmark = pytest.mark.django_db

SAID = {
    "triage": "This request's state no longer allows triage.",
    "resume": "That action is not available in this state.",
    "work": "Accept the request before starting work.",
}


def _in(state: RequestState) -> ContentRequest:
    item = open_request("DNA", "Explain pairing.")[0]
    ContentRequest.objects.filter(pk=item.pk).update(state=state)
    item.refresh_from_db()
    return item


def test_every_move_refuses_a_state_it_does_not_start_from(ada: User) -> None:
    for action, move in MOVES.items():
        for state in RequestState:
            if state in move.starts:
                continue
            item = _in(state)
            with pytest.raises(move.refused(state)) as refused:
                decided(item, action, by=ada)
            said = SAID["resume"] if action == "resume" and state == "requested" else None
            assert said is None or refused.value.says == said
            item.refresh_from_db()
            assert item.state == state and item.version == 1 and not item.decisions.exists()
            item.delete()


def test_the_table_says_what_the_callers_said() -> None:
    triaged = {RequestState.REQUESTED, RequestState.SNOOZED}
    worked = {RequestState.ACCEPTED, RequestState.IMPLEMENTING}
    assert {a: (set(m.starts), m.leaves) for a, m in MOVES.items()} == {
        "accept": (triaged, "accepted"),
        "decline": (triaged, "declined"),
        "merge": (triaged, "merged"),
        "snooze": (triaged, "snoozed"),
        "resume": ({RequestState.SNOOZED}, "requested"),
        "start": (worked, "implementing"),
        "assign": (worked, None),
        "assign_review": (worked, None),
        "region": (set(RequestState), None),
    }
    assert set(MOVES) == set(RequestAction)
    assert MOVES[RequestAction.ACCEPT].refused(RequestState.ACCEPTED).says == SAID["triage"]
    assert MOVES[RequestAction.START].refused(RequestState.REQUESTED).says == SAID["work"]


def test_a_change_cannot_carry_a_state() -> None:
    assert "state" not in {field.name for field in fields(Change)}


def test_a_move_that_keeps_the_state_logs_it_before_and_after(ada: User) -> None:
    item = _in(RequestState.SNOOZED)
    decided(item, RequestAction.REGION, by=ada, reason="biology", change=Change(region="biology"))
    item.refresh_from_db()
    decision = item.decisions.get()
    assert (item.state, item.region, item.version) == ("snoozed", "biology", 2)
    assert (decision.action, decision.before, decision.after) == ("region", "snoozed", "snoozed")
