"""A request's state has one writer: this table of moves (states and writers spec, S1).

Each move names the states it starts from, the state it leaves (or none, when it keeps the
state) and what refuses it, a check at a time in today's order. `decided` refuses a state the
move does not start from, then writes the fields its `Change` sets, the state the move leaves, a
new version and the decision that says so, in one save. A caller checks the request's version
first, and what else it must.
"""

from collections.abc import Mapping
from dataclasses import dataclass, fields
from datetime import datetime
from functools import reduce
from typing import Any

from django.utils import timezone

from code_api.accounts.services import User
from code_api.drafts.services import Draft
from code_api.errors import RequestError
from code_api.requests.models import (
    TRIAGED,
    WORKED,
    ContentRequest,
    RequestAction,
    RequestDecision,
    RequestState,
)

Action = RequestAction
State = RequestState


class NotInTriage(RequestError):
    says = "This request's state no longer allows triage."


class NotAvailable(RequestError):
    says = "That action is not available in this state."


class NotAccepted(RequestError):
    says = "Accept the request before starting work."


@dataclass(frozen=True)
class RequestMove:
    leaves: State | None
    # Each check in its turn: the states that pass it, and the refusal of one that does not.
    checks: tuple[tuple[frozenset[State], type[RequestError]], ...]

    @property
    def starts(self) -> frozenset[State]:
        every = frozenset(State)
        return reduce(lambda passed, check: passed & check[0], self.checks, every)

    def refused(self, state: str) -> type[RequestError]:
        """The refusal of a request in `state`, which this move does not start from."""
        return next(refusal for passing, refusal in self.checks if state not in passing)


TRIAGE = ((TRIAGED, NotInTriage),)
WORK = ((WORKED, NotAccepted),)

MOVES: dict[Action, RequestMove] = {
    Action.ACCEPT: RequestMove(State.ACCEPTED, TRIAGE),
    Action.DECLINE: RequestMove(State.DECLINED, TRIAGE),
    Action.MERGE: RequestMove(State.MERGED, TRIAGE),
    Action.SNOOZE: RequestMove(State.SNOOZED, TRIAGE),
    Action.RESUME: RequestMove(
        State.REQUESTED, (*TRIAGE, (frozenset({State.SNOOZED}), NotAvailable))
    ),
    Action.START: RequestMove(State.IMPLEMENTING, WORK),
    Action.ASSIGN: RequestMove(None, WORK),
    Action.ASSIGN_REVIEW: RequestMove(None, WORK),
    Action.REGION: RequestMove(None, ()),
}
# The moves a person must give a reason for.
REASONED = frozenset({Action.DECLINE, Action.MERGE, Action.SNOOZE})
# The moves triage decides: those that start from triage (decisions spec D3).
TRIAGE_MOVES = frozenset(action for action, move in MOVES.items() if move.checks[:1] == TRIAGE)


class _Unset:
    def __repr__(self) -> str:
        return "UNSET"


UNSET: Any = _Unset()


@dataclass(frozen=True)
class Change:
    """The fields of a request a decision may set besides its state; each left `UNSET` stays."""

    merged_node_id: str = UNSET
    merged_request: ContentRequest | None = UNSET
    snoozed_until: datetime | None = UNSET
    assignee: User | None = UNSET
    reviewer: User | None = UNSET
    draft: Draft | None = UNSET
    region: str = UNSET


def decided(
    item: ContentRequest,
    action: Action,
    *,
    by: User,
    reason: str = "",
    change: Change = Change(),  # noqa: B008 (frozen, so one shared default is safe)
    logged: Mapping[str, object] | None = None,
) -> None:
    """The one writer of a request's state and its log: `logged` is what the decision records
    beside it (a merge's target)."""
    move = MOVES[action]
    if item.state not in move.starts:
        raise move.refused(item.state)()
    before = item.state
    written = [field.name for field in fields(change) if getattr(change, field.name) is not UNSET]
    for name in written:
        setattr(item, name, getattr(change, name))
    if move.leaves is not None:
        item.state = move.leaves
    item.version += 1
    item.updated_at = timezone.now()
    item.save(update_fields=[*written, "state", "version", "updated_at"])
    RequestDecision.objects.create(
        request=item,
        actor=by,
        action=action,
        before=before,
        after=item.state,
        version=item.version,
        reason=reason,
        **(logged or {}),
    )
