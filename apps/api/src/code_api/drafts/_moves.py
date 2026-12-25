"""A draft's state has one writer: this table of moves (part 10 spec, A4).

Each move names the states it may start from, the state it leaves and the event it logs. A step
locks the draft and checks its state with `moving`, runs its own checks, and calls `done`, which
writes the state and its event in one transaction. Every other check stays the caller's, in
today's order.
"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

from django.db import transaction

from code_api.accounts.services import User
from code_api.drafts._look import Look
from code_api.drafts._refusals import Discarded, MoveNotDone, NoSuchDraft, WrongState
from code_api.drafts.models import Draft, DraftEvent

State = Draft.State
Kind = DraftEvent.Kind


@dataclass(frozen=True)
class MoveRule:
    starts: frozenset[str]
    leaves: str
    logs: str


MOVES: dict[str, MoveRule] = {
    "open": MoveRule(frozenset(), State.OPEN, Kind.OPENED),
    "submit": MoveRule(frozenset({State.OPEN}), State.SUBMITTED, Kind.SUBMITTED),
    "withdraw": MoveRule(frozenset({State.SUBMITTED}), State.OPEN, Kind.WITHDRAWN),
    "approve": MoveRule(frozenset({State.SUBMITTED}), State.APPROVED, Kind.APPROVED),
    "send_back": MoveRule(frozenset({State.SUBMITTED}), State.OPEN, Kind.SENT_BACK),
    # An operator takes back an approval; its log calls it a send back, as it always has.
    "unapprove": MoveRule(frozenset({State.APPROVED}), State.OPEN, Kind.SENT_BACK),
    "discard": MoveRule(frozenset({State.OPEN}), State.DISCARDED, Kind.DISCARDED),
    "land": MoveRule(frozenset({State.APPROVED}), State.APPROVED, Kind.LANDING),
    "landed": MoveRule(frozenset({State.APPROVED}), State.LANDED, Kind.LANDED),
}

# The state each event leaves, which replaying a log reads: derived, so the table says it once.
AFTER: dict[str, str] = {rule.logs: rule.leaves for rule in MOVES.values()}


@dataclass(frozen=True)
class Approval:
    """An approval's counts, kept on its event: questions answered, wrong, and blocks approved."""

    answered: int
    wrong: int
    blocks: int


class Move:
    """One move under way: the locked draft's look, and `done` to write it."""

    def __init__(self, draft: Draft, name: str) -> None:
        self.name = name
        self.look = Look(draft)
        self.event: DraftEvent | None = None

    @property
    def draft(self) -> Draft:
        return self.look.draft

    def done(
        self,
        *,
        by: User | None,
        reason: str = "",
        self_approved: bool = False,
        approval: Approval | None = None,
        revision: int | None = None,
    ) -> DraftEvent:
        rule = MOVES[self.name]
        self.draft.state = rule.leaves
        self.draft.save(update_fields=["state"])
        self.event = DraftEvent.objects.create(
            draft=self.draft,
            kind=rule.logs,
            by=by,
            revision=self.look.revision.number if revision is None else revision,
            reason=reason,
            self_approved=self_approved,
            answered=None if approval is None else approval.answered,
            wrong=None if approval is None else approval.wrong,
            blocks=None if approval is None else approval.blocks,
        )
        return self.event


def _chosen(draft: Draft, names: Sequence[str]) -> str:
    """The one of `names` the draft's state may take, or today's refusal naming them all."""
    if draft.state == State.DISCARDED:
        raise Discarded()
    for name in names:
        if draft.state in MOVES[name].starts:
            return name
    order = [state.value for state in State]
    needs = [state for name in names for state in sorted(MOVES[name].starts, key=order.index)]
    raise WrongState(draft.state, list(dict.fromkeys(needs)))


@contextmanager
def moving(draft: Draft, *names: str) -> Iterator[Move]:
    """Lock the draft, check its state may take one of `names`, and yield the move; the caller
    checks what else it must and calls `done`. Leaving without `done` raises; nothing is kept."""
    with moving_all([draft], *names) as [move]:
        yield move


@contextmanager
def moving_all(drafts: Sequence[Draft], *names: str) -> Iterator[list[Move]]:
    """`moving` for several drafts at once, locked in order of their key (a landing's)."""
    with transaction.atomic():
        locked = list(
            Draft.objects.select_for_update(of=("self",))
            .filter(pk__in=[draft.pk for draft in drafts])
            .order_by("pk")
        )
        held = {draft.pk: draft for draft in locked}
        for draft in drafts:
            if draft.pk not in held:
                raise NoSuchDraft(draft.public_id)
        moves = [Move(draft, _chosen(draft, names)) for draft in locked]
        yield moves
        if any(move.event is None for move in moves):
            raise MoveNotDone()
    # The caller's drafts take the states the moves wrote, from the rows already in hand.
    for draft in drafts:
        draft.state = held[draft.pk].state


def opened(draft: Draft, *, by: User) -> DraftEvent:
    """A new draft's first event: the one move that starts from nothing."""
    return DraftEvent.objects.create(draft=draft, kind=MOVES["open"].logs, by=by, revision=1)
