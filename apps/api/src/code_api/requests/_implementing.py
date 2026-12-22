"""Accepted requests become normal drafts; workflow stages follow those drafts."""

from datetime import datetime, timedelta
from uuid import UUID

from django.utils import timezone

from code_api.accounts.access import active
from code_api.accounts.models import User
from code_api.accounts.roles import Role, can_act_as
from code_api.drafts import services as drafts
from code_api.errors import RequestError
from code_api.requests._decisions import NoSuchRequest, _decided
from code_api.requests.models import ContentRequest
from code_schema import Level


def held(identity: UUID) -> ContentRequest:
    """The request, locked for this change."""
    item = ContentRequest.objects.select_for_update().filter(public_id=identity).first()
    if item is None:
        raise NoSuchRequest()
    return item


def _workable(item: ContentRequest, expected: int) -> None:
    if item.version != expected:
        raise RequestError("This request changed; reload first.")
    if item.state not in {"accepted", "implementing"}:
        raise RequestError("Accept the request before starting work.")


def _assignee(assignee: UUID | None, role: Role) -> User | None:
    owner = (
        None
        if assignee is None
        else User.objects.filter(public_id=assignee, is_active=True).first()
    )
    if assignee is not None and (owner is None or not can_act_as(owner.role, role)):
        noun = "reviewer" if role == Role.REVIEWER else "author"
        raise RequestError(f"Assign an active {noun}, or leave the request unassigned.")
    return owner


def assign_author(
    item: ContentRequest, assignee: UUID | None, *, expected: int, by: User
) -> ContentRequest:
    """Who writes it: an active author, or nobody. `item` is locked by the caller."""
    user = active(by, Role.AUTHOR, "work on a request")
    _workable(item, expected)
    owner = _assignee(assignee, Role.AUTHOR)
    said = "Unassigned" if owner is None else owner.name
    _decided(item, "assign", by=user, before=item.state, reason=said, assignee=owner)
    return item


def assign_reviewer(
    item: ContentRequest, assignee: UUID | None, *, expected: int, by: User
) -> ContentRequest:
    """Who reviews it: an active reviewer, or nobody. `item` is locked by the caller."""
    user = active(by, Role.AUTHOR, "work on a request")
    _workable(item, expected)
    owner = _assignee(assignee, Role.REVIEWER)
    said = "Unassigned" if owner is None else owner.name
    _decided(item, "assign_review", by=user, before=item.state, reason=said, reviewer=owner)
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
    if item.draft is not None and item.draft.state != "discarded":
        if item.draft.node_id != node_id:
            raise RequestError("This request already has a different draft.")
        return item
    _workable(item, expected)
    draft = drafts.open_new(
        node_id,
        title=item.title,
        claim=claim,
        region=region,
        level=level,
        minutes=minutes,
        by=user,
    )
    _decided(
        item,
        "start",
        by=user,
        before=item.state,
        draft=draft,
        state="implementing",
        assignee=item.assignee or user,
    )
    return item


def stage(item: ContentRequest) -> str:
    if item.draft is None:
        return "accepted"
    return {"open": "writing", "submitted": "waiting for review", "landed": "live"}.get(
        item.draft.state,
        item.draft.state,
    )


def stalled(item: ContentRequest, saved: datetime | None) -> bool:
    """Whether work has sat for 14 days; `saved` is the draft's last save, if it has one."""
    changed = item.updated_at if saved is None else max(item.updated_at, saved)
    return stage(item) not in {
        "approved",
        "live",
        "discarded",
    } and changed < timezone.now() - timedelta(days=14)
