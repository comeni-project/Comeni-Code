"""`/api/account/evidence` (M8.2 D4): a signed-in learner sends and fetches their own log."""

from typing import Any

from django.http import HttpRequest
from ninja import Router, Schema

from code_api import rates
from code_api.accounts.access import member, signed_in
from code_api.errors import Message
from code_api.learning import evidence
from code_api.learning.schemas import EvidenceRefusedOut

router = Router(tags=["learning"], auth=signed_in())

PER_MINUTE = 60  # batches an account may send in a minute


class BatchIn(Schema):
    entries: list[Any]


class StoredOut(Schema):
    seq: int | None


class PageOut(Schema):
    entries: list[dict[str, Any]]
    next: int | None


@router.post("", response={200: StoredOut, 422: EvidenceRefusedOut, 429: Message})
def send(request: HttpRequest, batch: BatchIn) -> StoredOut:
    user = member(request)
    if rates.over(f"evidence:{user.public_id}", PER_MINUTE, 60):
        raise evidence.TooManyBatches()
    return StoredOut(seq=evidence.store(user, evidence.read(batch.entries)))


@router.get("", response=PageOut)
def fetch(request: HttpRequest, after: int = 0) -> PageOut:
    entries, more = evidence.after(member(request), after)
    return PageOut(entries=entries, next=more)
