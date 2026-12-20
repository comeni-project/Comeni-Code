"""Author-only outline imports and explicit mapping into the human request queue."""

from datetime import timedelta
from typing import Any, Literal
from uuid import UUID

from django.http import HttpRequest
from django.utils import timezone
from ninja import Router, Schema
from pydantic import Field

from code_api.accounts.access import member, studio
from code_api.accounts.roles import Role
from code_api.ai.evaluation import PartScore
from code_api.errors import Message
from code_api.studio import skeletons
from code_api.studio.models import SkeletonImport

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))


class SkeletonIn(Schema):
    kind: Literal["college-board", "openstax", "galaxy-training", "carpentries"]
    url: str = Field(max_length=1000)
    version: str = Field(min_length=1, max_length=240)
    licence: str = Field(min_length=1, max_length=240)
    outline: str = Field(min_length=1, max_length=16000)
    rights: bool


class SkeletonScoreOut(Schema):
    key: str
    score: int
    reason: str
    rubric: str
    parts: dict[str, PartScore]


class SkeletonOut(Schema):
    public_id: UUID
    state: str
    version: int
    code: str
    source_kind: str
    source_url: str
    source_version: str
    licence: str
    outline: str
    result: skeletons.SkeletonReply | None
    scores: list[SkeletonScoreOut]
    mappings: dict[str, skeletons.StubMapping]
    sent: dict[str, str]


class SendSkeletonIn(Schema):
    version: int = Field(ge=1)
    mappings: dict[str, skeletons.StubMapping]
    note: str = Field(min_length=1, max_length=4000)


STUCK = timedelta(minutes=6)


def state(made: SkeletonImport) -> str:
    """An import no worker finished within STUCK reads as failed; reads never write (#503)."""
    since = made.started_at if made.state == "running" else made.created_at
    stuck = since is not None and since < timezone.now() - STUCK
    return "failed" if made.state in {"queued", "running"} and stuck else made.state


def out(made: SkeletonImport) -> SkeletonOut:
    shown = state(made)
    return SkeletonOut(
        public_id=made.public_id,
        state=shown,
        version=made.version,
        code="CA0603" if shown != made.state else made.code,
        source_kind=made.source_kind,
        source_url=made.source_url,
        source_version=made.source_version,
        licence=made.licence,
        outline=made.outline,
        result=None if not made.result else skeletons.SkeletonReply.model_validate(made.result),
        scores=made.scores,
        mappings=made.mappings,
        sent=made.sent,
    )


@router.get("", response=list[SkeletonOut])
def imports(request: HttpRequest) -> Any:
    return [out(made) for made in SkeletonImport.objects.order_by("-pk")[:100]]


@router.post("", response={200: SkeletonOut, 409: Message})
def create(request: HttpRequest, body: SkeletonIn) -> Any:
    return out(skeletons.create(by=member(request), **body.model_dump()))


@router.get("/{identity}", response={200: SkeletonOut, 404: Message})
def read(request: HttpRequest, identity: UUID) -> Any:
    made = SkeletonImport.objects.filter(public_id=identity).first()
    if made is None:
        raise skeletons.NoSuchImport()
    return out(made)


@router.post("/{identity}/send", response={200: SkeletonOut, 409: Message})
def send(request: HttpRequest, identity: UUID, body: SendSkeletonIn) -> Any:
    return out(
        skeletons.send(identity, body.version, body.mappings, by=member(request), note=body.note)
    )
