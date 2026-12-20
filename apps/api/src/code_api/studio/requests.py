"""Request intake and the transactional human gate (M7.1, W3.6)."""

from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from code_api.accounts.access import active
from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content import live
from code_api.content.models import Region
from code_api.errors import DomainError
from code_api.studio.models import ContentRequest, RequestDecision


class RequestError(DomainError):
    """A refused request operation; no state or decision is committed."""

    code = "CA0600"


class BadRequest(RequestError):
    """What a learner sent is not a request."""

    status = 422


class NoSuchRequest(RequestError):
    status = 404
    says = "No request has that id."


def get(identity: UUID, version: int) -> ContentRequest:
    """The request, locked for this change, if it is still the one the caller read."""
    item = ContentRequest.objects.select_for_update().filter(public_id=identity).first()
    if item is None:
        raise NoSuchRequest()
    if item.version != version:
        raise RequestError("This request changed; reload first.")
    return item


def lock_once(chosen: list[UUID], *others: UUID) -> None:
    """Lock a batch's requests, every batch in the same order so two never wait on each other."""
    if len(chosen) != len(set(chosen)):
        raise RequestError("Choose each request once.")
    list(
        ContentRequest.objects.select_for_update()
        .filter(public_id__in=[*chosen, *others])
        .order_by("pk")
    )


def create(title: str, description: str, *, by: User | None = None) -> ContentRequest:
    title, description = title.strip(), description.strip()
    if not title or len(title) > 240 or not description or len(description) > 4000:
        raise RequestError("A request needs a title (1–240) and description (1–4,000 characters).")
    return ContentRequest.objects.create(title=title, description=description, created_by=by)


@transaction.atomic
def decide(
    identity: UUID,
    action: str,
    *,
    expected_version: int,
    by: User,
    reason: str = "",
    node_id: str = "",
    target_request: UUID | None = None,
    until: datetime | None = None,
) -> ContentRequest:
    actor = active(by, Role.AUTHOR, "decide a request")
    lock_once([identity], *([] if target_request is None else [target_request]))
    item = get(identity, expected_version)
    if item.state not in {"requested", "snoozed"}:
        raise RequestError("This request's state no longer allows triage.")
    targets = {
        "accept": "accepted",
        "decline": "declined",
        "merge": "merged",
        "snooze": "snoozed",
        "resume": "requested",
    }
    if action not in targets or (action == "resume" and item.state != "snoozed"):
        raise RequestError("That action is not available in this state.")
    reason = reason.strip()
    if len(reason) > 4000 or (action in {"decline", "merge", "snooze"} and not reason):
        raise RequestError("Supply a reason of at most 4,000 characters.")
    target = None
    if action == "merge":
        if target_request is not None:
            target = (
                ContentRequest.objects.filter(
                    public_id=target_request,
                    state__in=["requested", "snoozed", "accepted", "implementing"],
                )
                .exclude(pk=item.pk)
                .first()
            )
            if target is None or node_id:
                raise RequestError(
                    "Choose one live request other than this request as the merge target."
                )
        elif node_id not in live.current().nodes:
            raise RequestError("Choose an existing indexed node to merge into.")
    if action == "snooze" and (
        until is None or timezone.is_naive(until) or until <= timezone.now()
    ):
        raise RequestError("Snooze needs a future time with a timezone.")
    before = item.state
    item.state = targets[action]
    item.version += 1
    item.merged_node_id = node_id if action == "merge" else ""
    item.merged_request = target
    item.snoozed_until = until if action == "snooze" else None
    item.updated_at = timezone.now()
    item.save(
        update_fields=[
            "state",
            "version",
            "merged_node_id",
            "merged_request",
            "snoozed_until",
            "updated_at",
        ]
    )
    if target is not None:
        item.submissions.update(request=target)
    RequestDecision.objects.create(
        request=item,
        actor=actor,
        action=action,
        before=before,
        after=item.state,
        version=item.version,
        reason=reason,
        node_id=item.merged_node_id,
        target_request=None if target is None else target.public_id,
        snoozed_until=item.snoozed_until,
    )
    return item


@transaction.atomic
def set_region(identity: UUID, version: int, region: str, *, by: User) -> ContentRequest:
    user = active(by, Role.AUTHOR, "decide a request")
    item = get(identity, version)
    if region and not Region.objects.filter(id=region).exists():
        raise RequestError("Choose a registered region.")
    item.region = region
    item.version += 1
    item.updated_at = timezone.now()
    item.save(update_fields=["region", "version", "updated_at"])
    RequestDecision.objects.create(
        request=item,
        actor=user,
        action="region",
        before=item.state,
        after=item.state,
        version=item.version,
        reason=region or "Unassigned region",
    )
    return item
