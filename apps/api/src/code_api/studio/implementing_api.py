"""S8 reads the real draft state and writes through the accepted-request service."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from django.db import transaction
from django.db.models import Count, Max, Q, QuerySet
from django.http import HttpRequest
from ninja import Router, Schema, Status
from pydantic import Field

from code_api.accounts.access import studio
from code_api.accounts.models import User
from code_api.accounts.roles import Role, can_act_as
from code_api.content.schemas import Message
from code_api.studio import implementing
from code_api.studio.models import ContentRequest
from code_api.studio.requests import RequestError
from code_api.studio.skeletons import StubProposal
from code_schema import Level
from code_schema.node import MAX_MINUTES

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))


class WorkItemOut(Schema):
    public_id: UUID
    title: str
    version: int
    stage: str
    assignee_id: UUID | None
    assignee: str
    draft_id: UUID | None
    node_id: str
    asked: int
    stalled: bool
    updated_at: datetime
    stub: StubProposal | None
    routes_blocked: int
    region: str
    reviewer_id: UUID | None
    reviewer: str


class WorkerOut(Schema):
    public_id: UUID
    name: str
    writing: int
    reviewing: int
    can_review: bool


class AssignmentIn(Schema):
    identity: UUID
    version: int = Field(ge=1)


class AssignWorkIn(Schema):
    items: list[AssignmentIn] = Field(min_length=1, max_length=50)
    assignee: UUID | None = None
    role: Literal["writer", "reviewer"] = "writer"


class StartWorkIn(Schema):
    version: int = Field(ge=1)
    node_id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=100)
    claim: str = Field(min_length=1, max_length=1000)
    region: str = Field(min_length=1, max_length=100)
    level: Level = Level.INTRODUCTORY
    minutes: int = Field(ge=1, le=MAX_MINUTES)


def ranked(items: QuerySet[ContentRequest]) -> QuerySet[ContentRequest]:
    """Work with what `out` reads, ranked by routes blocked, then demand, in one query (#509).

    A blocked route is a distinct set of goals; intake stores each set sorted.
    """
    return (
        items.select_related("draft", "assignee", "reviewer")
        .annotate(
            demand=Count("submissions", distinct=True),
            blocked=Count(
                "submissions__route_goals",
                distinct=True,
                filter=~Q(submissions__route_goals=[]),
            ),
            saved=Max("draft__revisions__saved_at"),
        )
        .order_by("-blocked", "-demand", "updated_at", "public_id")
    )


def one(item: ContentRequest) -> WorkItemOut:
    return out(ranked(ContentRequest.objects.filter(pk=item.pk)).get())


def out(item: ContentRequest) -> WorkItemOut:
    return WorkItemOut(
        public_id=item.public_id,
        title=item.title,
        version=item.version,
        stage=implementing.stage(item),
        assignee_id=None if item.assignee is None else item.assignee.public_id,
        assignee="Unassigned" if item.assignee is None else item.assignee.name,
        draft_id=None if item.draft is None else item.draft.public_id,
        node_id="" if item.draft is None else item.draft.node_id,
        asked=max(1, item.demand),  # type: ignore[attr-defined]
        stalled=implementing.stalled(item, item.saved),  # type: ignore[attr-defined]
        updated_at=item.updated_at,
        routes_blocked=item.blocked,  # type: ignore[attr-defined]
        region=item.region,
        reviewer_id=None if item.reviewer is None else item.reviewer.public_id,
        reviewer="Unassigned" if item.reviewer is None else item.reviewer.name,
        stub=None
        if not item.proposal.get("stub")
        else StubProposal.model_validate(item.proposal["stub"]),
    )


@router.get("", response=list[WorkItemOut])
def queue(request: HttpRequest, offset: int = 0) -> Any:
    items = ranked(ContentRequest.objects.filter(state__in=["accepted", "implementing"]))
    return [out(item) for item in items[max(0, offset) : max(0, offset) + 100]]


@router.get("/team", response=list[WorkerOut])
def team(request: HttpRequest) -> Any:
    items = ContentRequest.objects.filter(state__in=["accepted", "implementing"]).select_related(
        "draft"
    )
    rows = []
    for user in User.objects.filter(is_active=True).order_by("name", "pk"):
        if can_act_as(user.role, Role.AUTHOR):
            assigned = [item for item in items if item.assignee_id == user.pk]
            rows.append(
                WorkerOut(
                    public_id=user.public_id,
                    name=user.name,
                    writing=sum(
                        implementing.stage(item) in {"accepted", "writing"} for item in assigned
                    ),
                    reviewing=sum(
                        implementing.stage(item) == "waiting for review"
                        for item in items
                        if item.reviewer_id == user.pk
                    ),
                    can_review=can_act_as(user.role, Role.REVIEWER),
                )
            )
    return rows


@router.post("/assign", response={200: list[WorkItemOut], 409: Message})
def assign(request: HttpRequest, body: AssignWorkIn) -> Any:
    assert isinstance(request.user, User)
    try:
        with transaction.atomic():
            ids = [item.identity for item in body.items]
            if len(ids) != len(set(ids)):
                raise RequestError("Choose each request once.")
            list(
                ContentRequest.objects.select_for_update().filter(public_id__in=ids).order_by("pk")
            )
            return [
                one(
                    implementing.assign(
                        item.identity,
                        item.version,
                        body.assignee,
                        by=request.user,
                        reviewing=body.role == "reviewer",
                    )
                )
                for item in body.items
            ]
    except RequestError as error:
        return Status(409, Message(code="CA0600", detail=str(error)))


@router.post("/{identity}/start", response={200: WorkItemOut, 409: Message})
def start(request: HttpRequest, identity: UUID, body: StartWorkIn) -> Any:
    assert isinstance(request.user, User)
    try:
        return one(implementing.start(identity, by=request.user, **body.model_dump()))
    except (RequestError, ValueError) as error:
        return Status(409, Message(code="CA0600", detail=str(error)))
