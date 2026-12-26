"""Request intake and the transactional human gate (M7.1, W3.6)."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from code_api.accounts.services import Role, User, active
from code_api.content import services as content
from code_api.content import services as live
from code_api.errors import RequestError
from code_api.requests.models import ContentRequest, RequestDecision


class BadRequest(RequestError):
    """What a learner sent is not a request."""

    status = 422


class NoSuchRequest(RequestError):
    status = 404
    says = "No request has that id."


class NotAMergeTarget(RequestError):
    says = "Choose one live request other than this request as the merge target."


def locked(chosen: Sequence[UUID], *others: UUID) -> dict[UUID, ContentRequest]:
    """A batch's requests by id, locked in the same order for every batch, so two never wait on
    each other. Each chosen request must exist; `others` (merge targets) are there if they do."""
    if len(chosen) != len(set(chosen)):
        raise RequestError("Choose each request once.")
    rows = {
        item.public_id: item
        for item in ContentRequest.objects.select_for_update()
        .filter(public_id__in=[*chosen, *others])
        .order_by("pk")
    }
    if any(identity not in rows for identity in chosen):
        raise NoSuchRequest()
    return rows


def merge_target(
    action: str, named: UUID | None, rows: Mapping[UUID, ContentRequest]
) -> ContentRequest | None:
    """The request a decision merges into, from a batch's locked rows (`locked`): none unless the
    decision is a merge naming one, and refused when it names one there is not."""
    if action != "merge" or named is None:
        return None
    if named not in rows:
        raise NotAMergeTarget()
    return rows[named]


def _current(item: ContentRequest, expected: int) -> None:
    if item.version != expected:
        raise RequestError("This request changed; reload first.")


def _decided(
    item: ContentRequest,
    action: str,
    *,
    by: User,
    before: str,
    reason: str = "",
    logged: Mapping[str, object] | None = None,
    **fields: object,
) -> None:
    """The one writer of a request's state and its log (part 10 spec, A4): the fields that change
    (its state among them), a new version, and the decision that says so, a move that keeps the
    state included. `logged` is what the decision records beside them (a merge's target)."""
    for name, value in fields.items():
        setattr(item, name, value)
    item.version += 1
    item.updated_at = timezone.now()
    item.save(update_fields=[*fields, "version", "updated_at"])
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


@transaction.atomic
def decide(
    item: ContentRequest,
    action: str,
    *,
    expected: int,
    by: User,
    reason: str = "",
    node_id: str = "",
    target: ContentRequest | None = None,
    until: datetime | None = None,
) -> ContentRequest:
    """Triage one request, locked by the caller with its merge target (`locked`)."""
    actor = active(by, Role.AUTHOR, "decide a request")
    _current(item, expected)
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
    if action != "merge":
        target = None
    elif target is not None:
        live_states = {"requested", "snoozed", "accepted", "implementing"}
        if target.pk == item.pk or target.state not in live_states or node_id:
            raise NotAMergeTarget()
    if action == "merge" and target is None and node_id not in live.current().nodes:
        raise RequestError("Choose an existing indexed node to merge into.")
    if action == "snooze" and (
        until is None or timezone.is_naive(until) or until <= timezone.now()
    ):
        raise RequestError("Snooze needs a future time with a timezone.")
    merged = node_id if action == "merge" else ""
    snoozed = until if action == "snooze" else None
    if target is not None:
        item.submissions.update(request=target)
    _decided(
        item,
        action,
        by=actor,
        before=item.state,
        reason=reason,
        logged={
            "node_id": merged,
            "target_request": None if target is None else target.public_id,
            "snoozed_until": snoozed,
        },
        state=targets[action],
        merged_node_id=merged,
        merged_request=target,
        snoozed_until=snoozed,
    )
    return item


@transaction.atomic
def set_region(item: ContentRequest, region: str, *, expected: int, by: User) -> ContentRequest:
    """Its region, for a request locked by the caller (`locked`)."""
    user = active(by, Role.AUTHOR, "decide a request")
    _current(item, expected)
    if region and region not in {known.id for known in content.regions()}:
        raise RequestError("Choose a registered region.")
    _decided(
        item,
        "region",
        by=user,
        before=item.state,
        reason=region or "Unassigned region",
        region=region,
    )
    return item
