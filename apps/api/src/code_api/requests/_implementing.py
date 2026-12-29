"""Accepted requests become normal drafts; workflow stages follow those drafts."""

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from django.utils import timezone

from code_api.accounts import services as accounts
from code_api.accounts.services import Role, User, active, can_act_as
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_api.errors import RequestError
from code_api.requests._decisions import NoSuchRequest
from code_api.requests._moves import MOVES, Change, decided
from code_api.requests.models import ContentRequest, RequestAction
from code_schema import Level
from code_schema.node import NodeFields


def held(identity: UUID) -> ContentRequest:
    """The request, locked for this change."""
    item = ContentRequest.objects.select_for_update().filter(public_id=identity).first()
    if item is None:
        raise NoSuchRequest()
    return item


def _workable(item: ContentRequest, expected: int, action: RequestAction) -> None:
    if item.version != expected:
        raise RequestError("This request changed; reload first.")
    move = MOVES[action]
    if item.state not in move.starts:
        raise move.refused(item.state)()


class NotAssignable(RequestError):
    def __init__(self, role: Role) -> None:
        noun = "reviewer" if role == Role.REVIEWER else "author"
        super().__init__(f"Assign an active {noun}, or leave the request unassigned.")


def assignee(public_id: UUID | None, role: Role) -> User | None:
    """The member a route names to assign, or nobody: an active member who can act as `role`."""
    owner = None if public_id is None else accounts.active_member(public_id)
    if public_id is not None and owner is None:
        raise NotAssignable(role)
    return owner


def _assignable(owner: User | None, role: Role) -> User | None:
    if owner is not None and (not owner.is_active or not can_act_as(owner.role, role)):
        raise NotAssignable(role)
    return owner


def assign_author(
    item: ContentRequest, owner: User | None, *, expected: int, by: User
) -> ContentRequest:
    """Who writes it: an active author, or nobody. `item` is locked by the caller."""
    user = active(by, Role.AUTHOR, "work on a request")
    _workable(item, expected, RequestAction.ASSIGN)
    owner = _assignable(owner, Role.AUTHOR)
    said = "Unassigned" if owner is None else owner.name
    decided(item, RequestAction.ASSIGN, by=user, reason=said, change=Change(assignee=owner))
    return item


def assign_reviewer(
    item: ContentRequest, owner: User | None, *, expected: int, by: User
) -> ContentRequest:
    """Who reviews it: an active reviewer, or nobody. `item` is locked by the caller."""
    user = active(by, Role.AUTHOR, "work on a request")
    _workable(item, expected, RequestAction.ASSIGN_REVIEW)
    owner = _assignable(owner, Role.REVIEWER)
    said = "Unassigned" if owner is None else owner.name
    decided(item, RequestAction.ASSIGN_REVIEW, by=user, reason=said, change=Change(reviewer=owner))
    return item


def start(
    item: ContentRequest,
    *,
    expected: int,
    by: User,
    node_id: str,
    claim: str,
    region: str,
    level: Level,
    minutes: int,
) -> ContentRequest:
    """A draft for an accepted request; asked again for the same node, the same draft. `item` is
    locked by the caller (`held`)."""
    user = active(by, Role.AUTHOR, "work on a request")
    if item.draft is not None and item.draft.state != Draft.State.DISCARDED:
        if item.draft.node_id != node_id:
            raise RequestError("This request already has a different draft.")
        return item
    _workable(item, expected, RequestAction.START)
    chosen = NodeFields(title=item.title, claim=claim, region=region, level=level, minutes=minutes)
    draft = drafts.open_new(node_id, chosen, by=user)
    decided(
        item,
        RequestAction.START,
        by=user,
        change=Change(draft=draft, assignee=item.assignee or user),
    )
    return item


# Where work on an accepted request stands, read from its draft.
Stage = Literal["accepted", "writing", "waiting for review", "approved", "live", "discarded"]
STAGES: dict[str, Stage] = {
    Draft.State.OPEN: "writing",
    Draft.State.SUBMITTED: "waiting for review",
    Draft.State.APPROVED: "approved",
    Draft.State.LANDED: "live",
    Draft.State.DISCARDED: "discarded",
}
# The stages work has stopped at, for good or for review.
SETTLED: frozenset[Stage] = frozenset({"approved", "live", "discarded"})


def stage(item: ContentRequest) -> Stage:
    return "accepted" if item.draft is None else STAGES[item.draft.state]


def stalled(item: ContentRequest, saved: datetime | None) -> bool:
    """Whether work has sat for 14 days; `saved` is the draft's last save, if it has one."""
    changed = item.updated_at if saved is None else max(item.updated_at, saved)
    return stage(item) not in SETTLED and changed < timezone.now() - timedelta(days=14)
