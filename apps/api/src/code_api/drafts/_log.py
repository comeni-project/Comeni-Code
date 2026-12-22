"""A draft's log (M4.5 spec, M4R.5): every move, append-only, written by the move itself
(`_moves.py`), so replaying a draft's events gives its state."""

from collections.abc import Iterable

from code_api.drafts._moves import AFTER
from code_api.drafts.models import Draft, DraftEvent


def history(draft: Draft) -> list[DraftEvent]:
    """Oldest first. By id, not time: two events in one transaction share a clock."""
    return list(draft.events.order_by("id").select_related("by"))


def events(draft: Draft, *kinds: str) -> list[DraftEvent]:
    """The draft's events of these kinds, newest first."""
    return list(draft.events.filter(kind__in=kinds).order_by("-id"))


def last_events(drafts: Iterable[Draft], *kinds: str) -> dict[int, DraftEvent]:
    """Each draft's latest event of any of `kinds`, by the draft's key, in one query."""
    found = (
        DraftEvent.objects.filter(draft__in=list(drafts), kind__in=kinds)
        .order_by("draft", "-id")
        .distinct("draft")
        .select_related("by")
    )
    return {event.draft_id: event for event in found}


def replay(log: Iterable[DraftEvent]) -> str | None:
    state = None
    for event in log:
        state = AFTER[event.kind]
    return state
