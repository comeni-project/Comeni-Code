"""`/api/account/evidence` (M8.2 D4): a signed-in learner sends and fetches their own log."""

from typing import Any
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema

from code_api import rates
from code_api.accounts.access import member, signed_in
from code_api.accounts.services import User
from code_api.errors import Message
from code_api.learning import evidence

router = Router(tags=["learning"], auth=signed_in())

PER_MINUTE = 60  # batches an account may send in a minute


def _theirs(request: HttpRequest, account: UUID) -> User:
    """The signed-in account, when it is the one the browser means. A tab left open while someone
    else signs in from another still shows the first person: the cookie is no longer theirs."""
    user = member(request)
    if user.public_id != account:
        raise evidence.AnotherAccount()
    return user


class BatchIn(Schema):
    account: UUID  # whose entries these are
    entries: list[Any]


class StoredOut(Schema):
    evidence: str  # the account's fingerprint after


class PageOut(Schema):
    entries: list[dict[str, Any]]
    seen: int  # the seq to ask after next
    more: bool
    evidence: str


@router.post(
    "",
    response={200: StoredOut, 409: Message, 422: Message, 429: Message},
)
def send(request: HttpRequest, batch: BatchIn) -> StoredOut:
    user = _theirs(request, batch.account)
    if rates.over(f"evidence:{user.public_id}", PER_MINUTE, 60):
        raise evidence.TooManyBatches()
    evidence.store(user, evidence.read(batch.entries))
    return StoredOut(evidence=evidence.fingerprint(user))


@router.get("", response={200: PageOut, 409: Message})
def fetch(request: HttpRequest, account: UUID, after: int = 0) -> PageOut:
    user = _theirs(request, account)
    page = evidence.after(user, after)
    return PageOut(**page._asdict(), evidence=evidence.fingerprint(user))
