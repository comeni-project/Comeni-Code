"""Requests changed as their routes change them: the rows resolved and locked, then the service."""

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db import transaction

from code_api.accounts.services import Role
from code_api.requests import services as requests
from code_api.requests.services import ContentRequest


def assign(
    identity: UUID, version: int, assignee: UUID | None, *, by: Any, reviewing: bool = False
) -> ContentRequest:
    chosen = requests.assign_reviewer if reviewing else requests.assign_author
    role = Role.REVIEWER if reviewing else Role.AUTHOR
    with transaction.atomic():
        owner = requests.assignee(assignee, role)
        return chosen(requests.held(identity), owner, expected=version, by=by)


def start(identity: UUID, version: int, **fields: Any) -> ContentRequest:
    with transaction.atomic():
        return requests.start_implementing(requests.held(identity), expected=version, **fields)


def decide(
    identity: UUID,
    action: str,
    *,
    expected_version: int,
    by: Any,
    reason: str = "",
    node_id: str = "",
    target_request: UUID | None = None,
    until: datetime | None = None,
) -> ContentRequest:
    with transaction.atomic():
        rows = requests.locked([identity], *([] if target_request is None else [target_request]))
        target = None
        if target_request is not None:
            target = rows.get(target_request)
            if target is None:
                raise requests.NotAMergeTarget()
        return requests.decide(
            rows[identity],
            action,
            expected=expected_version,
            by=by,
            reason=reason,
            node_id=node_id,
            target=target,
            until=until,
        )


def set_region(identity: UUID, version: int, region: str, *, by: Any) -> ContentRequest:
    with transaction.atomic():
        item = requests.locked([identity])[identity]
        return requests.set_region(item, region, expected=version, by=by)


def send_skeleton(
    identity: UUID, version: int, mappings: dict[str, Any], *, by: Any, note: str
) -> requests.SkeletonImport:
    return requests.send_skeleton(
        requests.skeleton(identity), mappings, expected=version, by=by, note=note
    )
