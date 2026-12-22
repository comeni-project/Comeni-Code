"""Implementing a request as its routes do it: the row resolved and locked, then the service."""

from typing import Any
from uuid import UUID

from django.db import transaction

from code_api.requests import services as requests
from code_api.requests.services import ContentRequest


def assign(
    identity: UUID, version: int, assignee: UUID | None, *, by: Any, reviewing: bool = False
) -> ContentRequest:
    chosen = requests.assign_reviewer if reviewing else requests.assign_author
    with transaction.atomic():
        return chosen(requests.held(identity), assignee, expected=version, by=by)


def start(identity: UUID, version: int, **fields: Any) -> ContentRequest:
    with transaction.atomic():
        return requests.start_implementing(requests.held(identity), expected=version, **fields)
