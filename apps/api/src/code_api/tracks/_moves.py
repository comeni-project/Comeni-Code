"""A connecting text's state has one writer: this table of moves (states and writers spec, S2).

Each move names the states it starts from, the state it leaves and whether it logs. A move that
logs is a reviewer's (an edit, an approval, a rewrite and its answer): a new version and a review
event. The two that log nothing are the model's: a bundle's generated texts, and a rewrite that
failed going back. The review history shows only what people did.
"""

from dataclasses import dataclass, fields
from typing import Any

from code_api.accounts.services import User
from code_api.errors import RequestError
from code_api.tracks._flags import flags
from code_api.tracks.models import (
    ConnectingText,
    RouteBundle,
    TextAction,
    TextOrigin,
    TextReviewEvent,
    TextState,
)

State = TextState
EVERY = frozenset(State)


class NothingToApprove(RequestError):
    says = "Write or generate text before approving."


class RewriteReplaced(RequestError):
    says = "A newer edit replaced this rewrite."


@dataclass(frozen=True)
class TextMove:
    starts: frozenset[State]
    # The state it leaves; None for as its text reads (ready with text, else pending).
    leaves: State | None
    logs: bool
    refusal: type[RequestError] = RequestError
    # Whether it writes the text's flags as its text reads: a move that writes text, and an
    # approval (which a flag needs a note for). A rewrite and its undoing leave them.
    flags: bool = True


APPROVABLE = frozenset({State.READY, State.APPROVED})
# What a reviewer sends; self-approve and rewritten are what the server makes of two of them.
REVIEWED = frozenset({TextAction.APPROVE, TextAction.EDIT, TextAction.REWRITE})
REWRITING = frozenset({State.REWRITING})

MOVES: dict[str, TextMove] = {
    TextAction.EDIT: TextMove(EVERY, State.READY, logs=True),
    TextAction.APPROVE: TextMove(APPROVABLE, State.APPROVED, logs=True, refusal=NothingToApprove),
    TextAction.SELF_APPROVE: TextMove(
        APPROVABLE, State.APPROVED, logs=True, refusal=NothingToApprove
    ),
    TextAction.REWRITE: TextMove(EVERY, State.REWRITING, logs=True, flags=False),
    TextAction.REWRITTEN: TextMove(REWRITING, State.READY, logs=True, refusal=RewriteReplaced),
    "generated": TextMove(EVERY, State.READY, logs=False),
    "unrewritten": TextMove(REWRITING, None, logs=False, refusal=RewriteReplaced, flags=False),
}


class _Unset:
    def __repr__(self) -> str:
        return "UNSET"


UNSET: Any = _Unset()


@dataclass(frozen=True)
class TextChange:
    """What a move writes besides the state and flags: the text, and who wrote it."""

    text: str = UNSET
    origin: TextOrigin | str = UNSET


def moved(
    item: ConnectingText, action: str, change: TextChange, *, by: User | None = None, note: str = ""
) -> None:
    """The one writer of a text's state, and of its review events."""
    move = MOVES[action]
    if item.state not in move.starts:
        raise move.refusal()
    written = [field.name for field in fields(change) if getattr(change, field.name) is not UNSET]
    for name in written:
        setattr(item, name, getattr(change, name))
    if move.flags:
        item.flags = flags(item.text, item.context)
    item.state = move.leaves or (State.READY if item.text else State.PENDING)
    if move.logs:
        item.version += 1
    also = [*(["flags"] if move.flags else []), "state", *(["version"] if move.logs else [])]
    item.save(update_fields=[*written, *also])
    if move.logs:
        TextReviewEvent.objects.create(
            text=item, actor=by, action=action, version=item.version, note=note, body=item.text
        )


def _generated(bundle: RouteBundle, values: dict[str, str]) -> None:
    """The model's texts for a bundle, each ready for review."""
    for item in bundle.connecting_texts.all():
        moved(item, "generated", TextChange(text=values[item.key], origin=TextOrigin.MODEL))
