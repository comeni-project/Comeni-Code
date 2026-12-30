"""A node being written: its revisions, its state, its log and its checks (part 10 spec, A2).

This module is the app's interface: other apps use only the names in `__all__`. A draft's state is
written only by its moves (`moving`); a draft is read through a `Look`, which works each thing out
once per request.
"""

from django.db.models import QuerySet

from code_api.drafts._checks import (
    Item,
    Overlay,
    indexed_ids,
    link_lines,
    live_nodes,
    unlanded_links,
)
from code_api.drafts._log import events, history, last_events, replay
from code_api.drafts._look import Look, contributors, in_place, looks, need_contributor
from code_api.drafts._moves import AFTER, MOVES, Approval, Move, MoveRule, moving, moving_all
from code_api.drafts._parts import DraftPart, parts
from code_api.drafts._reading import (
    folder_of,
    get,
    images_of,
    latest,
    need,
    node_of,
    read,
    readable,
)
from code_api.drafts._refusals import (
    AlreadyANode,
    AlreadyOpen,
    CannotEdit,
    Discarded,
    Garbled,
    MoveNotDone,
    NoSuchDraft,
    NotAllowed,
    NotIndexed,
    Refused,
    Stale,
    Unreadable,
    WrongState,
)
from code_api.drafts._saving import (
    Checked,
    Made,
    Saved,
    check,
    discard,
    open_existing,
    open_new,
    save,
)
from code_api.drafts.models import LIVE_STATES, Asset, Draft, DraftEvent, DraftState, Revision

__all__ = [
    "AFTER",
    "LIVE_STATES",
    "MOVES",
    "AlreadyANode",
    "AlreadyOpen",
    "Approval",
    "Asset",
    "CannotEdit",
    "Checked",
    "Discarded",
    "Draft",
    "DraftPart",
    "DraftEvent",
    "DraftState",
    "Garbled",
    "Item",
    "Look",
    "Made",
    "Move",
    "MoveNotDone",
    "MoveRule",
    "NoSuchDraft",
    "NotAllowed",
    "NotIndexed",
    "Overlay",
    "Refused",
    "Revision",
    "Saved",
    "Stale",
    "Unreadable",
    "WrongState",
    "check",
    "contributors",
    "discard",
    "events",
    "get",
    "history",
    "images_of",
    "in_place",
    "in_state",
    "indexed_ids",
    "last_events",
    "latest",
    "folder_of",
    "link_lines",
    "live_nodes",
    "lock",
    "looks",
    "moving",
    "moving_all",
    "need",
    "need_contributor",
    "node_of",
    "open_existing",
    "open_new",
    "parts",
    "read",
    "readable",
    "replay",
    "save",
    "unlanded_links",
]


def lock(draft: Draft) -> Draft:
    """The draft's row, locked for the caller's transaction."""
    return Draft.objects.select_for_update(of=("self",)).get(pk=draft.pk)


def in_state(*states: str) -> QuerySet[Draft]:
    """The drafts in any of `states`, for a list to prefetch over once."""
    return Draft.objects.filter(state__in=states)
