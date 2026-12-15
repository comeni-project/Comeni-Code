"""`/api/account/evidence` (M8.2 D4): a signed-in learner sends and fetches their own log."""

import time
from typing import Any

from django.core.cache import cache
from django.http import HttpRequest
from ninja import Router, Schema, Status

from code_api.accounts.access import signed_in
from code_api.accounts.models import User
from code_api.content.schemas import Message
from code_api.learning import evidence

router = Router(tags=["learning"], auth=signed_in())

PER_MINUTE = 60  # batches an account may send in a minute


class BatchIn(Schema):
    entries: list[Any]


class StoredOut(Schema):
    seq: int | None


class PageOut(Schema):
    entries: list[dict[str, Any]]
    next: int | None


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)
    return user


def _too_many(user: User) -> bool:
    """A per-account count of batches in the current minute, in the shared cache (Redis)."""
    key = f"evidence:{user.public_id}:{int(time.time()) // 60}"
    cache.add(key, 0, timeout=70)
    return cache.incr(key) > PER_MINUTE


@router.post("", response={200: StoredOut, 422: Message, 429: Message})
def send(request: HttpRequest, batch: BatchIn) -> StoredOut | Status[Message]:
    user = _user(request)
    if _too_many(user):
        return Status(
            429, Message(code="CA0116", detail="Too many batches; try again in a minute.")
        )
    try:
        entries = evidence.read(batch.entries)
    except evidence.Refused as refused:
        return Status(422, Message(code="CA0115", detail=f"Nothing was kept: {refused}."))
    return StoredOut(seq=evidence.store(user, entries))


@router.get("", response=PageOut)
def fetch(request: HttpRequest, after: int = 0) -> PageOut:
    entries, more = evidence.after(_user(request), after)
    return PageOut(entries=entries, next=more)
