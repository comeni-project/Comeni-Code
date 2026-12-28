"""What learners and skeletons ask for, and its triage (M7, D3; M4.9): the public intake, the
staff queue and its decisions, implementing an accepted request, and skeleton imports."""

from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from django.db import transaction
from django.db.models import Count, Exists, Max, OuterRef, Prefetch, Q, QuerySet
from django.http import HttpRequest
from django.utils import timezone
from ninja import Router, Schema
from pydantic import AfterValidator, BeforeValidator, Field

from code_api import rates
from code_api.accounts import services as accounts
from code_api.accounts.access import member, studio
from code_api.accounts.services import Role, can_act_as
from code_api.ai.services import PartScore
from code_api.config.limits import MAX_GOALS
from code_api.content import services as content
from code_api.drafts.services import Draft
from code_api.errors import Message
from code_api.jobs.services import JobWord
from code_api.requests import services as requests
from code_api.requests.services import (
    TRIAGE_MOVES,
    TRIAGED,
    WORKED,
    ContentRequest,
    Grouping,
    RequestAction,
    RequestDecision,
    RequestState,
    RequestSubmission,
    RequestType,
    SkeletonImport,
    Stage,
    StubProposal,
)
from code_schema import Level
from code_schema.node import MAX_MINUTES

public = Router(tags=["requests"])
staff = Router(tags=["studio"], auth=studio(Role.AUTHOR))


class RequestIn(Schema):
    request_id: UUID
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(min_length=1, max_length=4000)
    missing_node_id: str | None = Field(default=None, max_length=100)
    route_goals: list[str] = Field(default_factory=list, max_length=MAX_GOALS)


# What a learner's receipt says: the request's state, or its draft's as a learner would put it.
Receipt = Literal[
    "requested",
    "snoozed",
    "accepted",
    "merged",
    "declined",
    "implementing",
    "drafted",
    "approved",
    "live",
    "discarded",
]
RECEIPTS: dict[str, Receipt] = {
    Draft.State.OPEN: "implementing",
    Draft.State.SUBMITTED: "drafted",
    Draft.State.APPROVED: "approved",
    Draft.State.LANDED: "live",
    Draft.State.DISCARDED: "discarded",
}


class ReceiptOut(Schema):
    receipt: UUID
    title: str
    state: Receipt
    reason: str
    node_id: str


class DecisionOut(Schema):
    action: RequestAction
    reason: str
    actor: str
    version: int
    created_at: datetime


class EarlierOut(Schema):
    public_id: UUID
    state: RequestState
    reason: str


class ContentRequestOut(Schema):
    public_id: UUID
    title: str
    description: str
    state: RequestState
    version: int
    asked: int
    created_at: datetime
    updated_at: datetime
    snoozed_until: datetime | None
    merged_node_id: str
    decisions: list[DecisionOut]
    proposal: dict[str, Any]
    submission_notes: list[str]
    region: str
    request_type: RequestType
    suggestions: list[dict[str, Any]]
    grouping_state: Grouping
    merged_request: UUID | None
    blocked_routes: list[list[str]]
    earlier: EarlierOut | None


def _triaged(action: RequestAction) -> RequestAction:
    """A decision's action is a triage move: any other is a request's work, not its triage."""
    if action not in TRIAGE_MOVES:
        raise ValueError("Choose a triage action.")
    return action


class DecisionIn(Schema):
    identity: UUID
    version: int = Field(ge=1)
    action: Annotated[RequestAction, AfterValidator(_triaged)]
    reason: str = Field(default="", max_length=4000)
    node_id: str = Field(default="", max_length=240)
    target_request: UUID | None = None
    until: datetime | None = None


class BulkIn(Schema):
    decisions: list[DecisionIn] = Field(min_length=1, max_length=50)


class RegionTargetIn(Schema):
    identity: UUID
    version: int = Field(ge=1)


class RequestRegionIn(Schema):
    items: list[RegionTargetIn] = Field(min_length=1, max_length=50)
    region: str = Field(max_length=100)


class RequestFacetsOut(Schema):
    states: dict[str, int]
    regions: list[dict[str, str]]
    total: int


def loaded(items: QuerySet[ContentRequest]) -> QuerySet[ContentRequest]:
    """Requests with everything `out` reads, in a fixed number of queries."""
    return items.select_related("merged_request", "earlier", "grouping_job").prefetch_related(
        Prefetch("submissions", queryset=RequestSubmission.objects.order_by("pk")),
        Prefetch("decisions", queryset=RequestDecision.objects.select_related("actor")),
        "earlier__decisions",
    )


def earlier_out(item: ContentRequest) -> EarlierOut | None:
    earlier = item.earlier
    if earlier is None:
        return None
    declines = [d for d in earlier.decisions.all() if d.action == "decline"]
    return EarlierOut(
        public_id=earlier.public_id,
        state=RequestState(earlier.state),
        reason=declines[-1].reason if declines else "",
    )


def out(item: ContentRequest) -> ContentRequestOut:
    submissions = list(item.submissions.all())
    return ContentRequestOut(
        public_id=item.public_id,
        title=item.title,
        description=item.description,
        state=RequestState(item.state),
        version=item.version,
        asked=max(1, len(submissions)),
        created_at=item.created_at,
        updated_at=item.updated_at,
        snoozed_until=item.snoozed_until,
        merged_node_id=item.merged_node_id,
        decisions=[
            DecisionOut(
                action=RequestAction(d.action),
                reason=d.reason,
                actor=d.actor.name if d.actor else "Former member",
                version=d.version,
                created_at=d.created_at,
            )
            for d in item.decisions.all()
        ],
        proposal=item.proposal,
        submission_notes=[submission.description for submission in submissions[:100]],
        region=item.region,
        request_type=RequestType(item.request_type),
        suggestions=item.suggestions,
        grouping_state=item.grouping_state,
        merged_request=None if item.merged_request is None else item.merged_request.public_id,
        blocked_routes=[
            list(goals)
            for goals in sorted(
                {
                    tuple(sorted(set(submission.route_goals)))
                    for submission in submissions
                    if submission.route_goals
                }
            )
        ],
        earlier=earlier_out(item),
    )


def receipt_out(submission: RequestSubmission) -> ReceiptOut:
    item = submission.request
    while item.merged_request is not None:
        item = item.merged_request
    last = item.decisions.filter(action="decline").order_by("-version").first()
    return ReceiptOut(
        receipt=submission.public_id,
        title=submission.title,
        state=cast(Receipt, item.state) if item.draft is None else RECEIPTS[item.draft.state],
        reason=last.reason if last and item.state == ContentRequest.State.DECLINED else "",
        node_id=item.merged_node_id,
    )


@public.post("", response={200: ReceiptOut, 409: Message, 422: Message, 429: Message})
def submit(request: HttpRequest, body: RequestIn) -> Any:
    rates.limit(request, "requests")
    return receipt_out(
        requests.submit(
            body.request_id,
            body.title,
            body.description,
            missing_node_id=body.missing_node_id,
            route_goals=body.route_goals,
        )
    )


@public.get("/{identity}", response={200: ReceiptOut, 404: Message})
def status(request: HttpRequest, identity: UUID) -> Any:
    submission = (
        RequestSubmission.objects.select_related("request").filter(public_id=identity).first()
    )
    if submission is None:
        raise requests.NoSuchRequest("No request receipt has that id.")
    return receipt_out(submission)


@staff.get("", response=list[ContentRequestOut])
def queue(
    request: HttpRequest,
    state: Annotated[RequestState | None, BeforeValidator(lambda given: given or None)] = None,
    q: str = "",
    offset: int = 0,
    region: str = "",
    kind: str = "",
    view: str = "",
    older_days: int = 0,
    min_asked: int = 0,
) -> Any:
    items = ContentRequest.objects.all()
    if state:
        items = items.filter(state=state)
    if q:
        items = items.filter(title__icontains=q[:240])
    if region:
        items = items.filter(region=region[:100])
    if kind:
        items = items.filter(request_type=kind[:16])
    if older_days > 0:
        items = items.filter(created_at__lte=timezone.now() - timedelta(days=min(older_days, 3650)))
    if min_asked > 1:
        items = items.annotate(demand=Count("submissions")).filter(
            demand__gte=min(min_asked, 10000)
        )
    if view == "duplicates":
        items = items.filter(suggestions__contains=[{"kind": "request"}])
    elif view == "blocking":
        attempts = RequestSubmission.objects.filter(request_id=OuterRef("pk")).exclude(
            route_goals=[]
        )
        items = items.filter(Exists(attempts))
    elif view == "decided":
        items = items.filter(updated_at__gte=timezone.now() - timedelta(days=7)).exclude(
            state__in=TRIAGED
        )
    return [out(item) for item in loaded(items)[max(0, offset) : max(0, offset) + 100]]


@staff.get("/facets", response=RequestFacetsOut)
def facets(request: HttpRequest) -> Any:
    return RequestFacetsOut(
        states={
            row["state"]: row["count"]
            for row in ContentRequest.objects.values("state").annotate(count=Count("pk"))
        },
        regions=[{"id": region.id, "name": region.name} for region in content.regions()],
        total=ContentRequest.objects.count(),
    )


@staff.post("/region", response={200: list[ContentRequestOut], 409: Message})
def assign_region(request: HttpRequest, body: RequestRegionIn) -> Any:
    by = member(request)
    with transaction.atomic():
        rows = requests.locked([item.identity for item in body.items])
        return [
            out(requests.set_region(rows[item.identity], body.region, expected=item.version, by=by))
            for item in body.items
        ]


@staff.post("/{identity}/grouping", response={200: ContentRequestOut, 404: Message, 409: Message})
def group(request: HttpRequest, identity: UUID) -> Any:
    with transaction.atomic():
        return out(requests.regroup(requests.held(identity)))


@staff.post("/decisions", response={200: list[ContentRequestOut], 409: Message})
def decisions(request: HttpRequest, body: BulkIn) -> Any:
    by = member(request)
    with transaction.atomic():
        rows = requests.locked(
            [decision.identity for decision in body.decisions],
            *[d.target_request for d in body.decisions if d.target_request is not None],
        )
        changed = [
            requests.decide(
                rows[decision.identity],
                decision.action,
                expected=decision.version,
                by=by,
                reason=decision.reason,
                node_id=decision.node_id,
                target=requests.merge_target(decision.action, decision.target_request, rows),
                until=decision.until,
            )
            for decision in body.decisions
        ]
        return [out(item) for item in changed]


# ── Implementing (M7) ──

work = Router(tags=["studio"], auth=studio(Role.AUTHOR))


class WorkItemOut(Schema):
    public_id: UUID
    title: str
    version: int
    stage: Stage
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
    return work_out(ranked(ContentRequest.objects.filter(pk=item.pk)).get())


def work_out(item: ContentRequest) -> WorkItemOut:
    return WorkItemOut(
        public_id=item.public_id,
        title=item.title,
        version=item.version,
        stage=requests.stage(item),
        assignee_id=None if item.assignee is None else item.assignee.public_id,
        assignee="Unassigned" if item.assignee is None else item.assignee.name,
        draft_id=None if item.draft is None else item.draft.public_id,
        node_id="" if item.draft is None else item.draft.node_id,
        asked=max(1, item.demand),  # type: ignore[attr-defined]
        stalled=requests.stalled(item, item.saved),  # type: ignore[attr-defined]
        updated_at=item.updated_at,
        routes_blocked=item.blocked,  # type: ignore[attr-defined]
        region=item.region,
        reviewer_id=None if item.reviewer is None else item.reviewer.public_id,
        reviewer="Unassigned" if item.reviewer is None else item.reviewer.name,
        stub=None
        if not item.proposal.get("stub")
        else StubProposal.model_validate(item.proposal["stub"]),
    )


@work.get("", response=list[WorkItemOut], summary="Queue")
def work_queue(request: HttpRequest, offset: int = 0) -> Any:
    items = ranked(ContentRequest.objects.filter(state__in=WORKED))
    return [work_out(item) for item in items[max(0, offset) : max(0, offset) + 100]]


# The stages that are still an author's to write.
WRITING: frozenset[Stage] = frozenset({"accepted", "writing"})


@work.get("/team", response=list[WorkerOut])
def team(request: HttpRequest) -> Any:
    items = ContentRequest.objects.filter(state__in=WORKED).select_related("draft")
    rows = []
    for user in accounts.active_members():
        if can_act_as(user.role, Role.AUTHOR):
            assigned = [item for item in items if item.assignee_id == user.pk]
            rows.append(
                WorkerOut(
                    public_id=user.public_id,
                    name=user.name,
                    writing=sum(requests.stage(item) in WRITING for item in assigned),
                    reviewing=sum(
                        requests.stage(item) == "waiting for review"
                        for item in items
                        if item.reviewer_id == user.pk
                    ),
                    can_review=can_act_as(user.role, Role.REVIEWER),
                )
            )
    return rows


@work.post("/assign", response={200: list[WorkItemOut], 409: Message})
def assign(request: HttpRequest, body: AssignWorkIn) -> Any:
    by = member(request)
    with transaction.atomic():
        rows = requests.locked([item.identity for item in body.items])
        if body.role == "reviewer":
            assign, role = requests.assign_reviewer, Role.REVIEWER
        else:
            assign, role = requests.assign_author, Role.AUTHOR
        owner = requests.assignee(body.assignee, role)
        return [
            one(assign(rows[item.identity], owner, expected=item.version, by=by))
            for item in body.items
        ]


@work.post("/{identity}/start", response={200: WorkItemOut, 409: Message})
def start(request: HttpRequest, identity: UUID, body: StartWorkIn) -> Any:
    fields = body.model_dump()
    expected = fields.pop("version")
    with transaction.atomic():
        made = requests.start_implementing(
            requests.held(identity), expected=expected, by=member(request), **fields
        )
    return one(made)


# ── Skeletons (M4.9) ──

skeletons = Router(tags=["studio"], auth=studio(Role.AUTHOR))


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
    state: JobWord
    version: int
    code: str
    source_kind: str
    source_url: str
    source_version: str
    licence: str
    outline: str
    result: requests.SkeletonReply | None
    scores: list[SkeletonScoreOut]
    mappings: dict[str, requests.StubMapping]
    sent: dict[str, str]


class SendSkeletonIn(Schema):
    version: int = Field(ge=1)
    mappings: dict[str, requests.StubMapping]
    note: str = Field(min_length=1, max_length=4000)


def skeleton_out(made: SkeletonImport) -> SkeletonOut:
    """An import as Studio shows it; a stuck one reads as failed with CA0603, from its job (#503,
    part 9 spec, J4)."""
    return SkeletonOut(
        public_id=made.public_id,
        state=made.state,
        version=made.version,
        code=made.code,
        source_kind=made.source_kind,
        source_url=made.source_url,
        source_version=made.source_version,
        licence=made.licence,
        outline=made.outline,
        result=None if not made.result else requests.SkeletonReply.model_validate(made.result),
        scores=made.scores,
        mappings=made.mappings,
        sent=made.sent,
    )


@skeletons.get("", response=list[SkeletonOut])
def imports(request: HttpRequest) -> Any:
    return [
        skeleton_out(made)
        for made in SkeletonImport.objects.select_related("job").order_by("-pk")[:100]
    ]


@skeletons.post("", response={200: SkeletonOut, 409: Message})
def create(request: HttpRequest, body: SkeletonIn) -> Any:
    return skeleton_out(requests.import_skeleton(by=member(request), **body.model_dump()))


@skeletons.get("/{identity}", response={200: SkeletonOut, 404: Message})
def read(request: HttpRequest, identity: UUID) -> Any:
    return skeleton_out(requests.skeleton(identity))


@skeletons.post("/{identity}/send", response={200: SkeletonOut, 404: Message, 409: Message})
def send(request: HttpRequest, identity: UUID, body: SendSkeletonIn) -> Any:
    with transaction.atomic():
        sent = requests.send_skeleton(
            requests.held_skeleton(identity),
            body.mappings,
            expected=body.version,
            by=member(request),
            note=body.note,
        )
    return skeleton_out(sent)
