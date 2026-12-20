"""Bounded learner intake and staff triage; only the service can move queue state."""

from datetime import datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef, Prefetch, QuerySet
from django.http import HttpRequest
from django.utils import timezone
from ninja import Router, Schema
from pydantic import Field

from code_api import rates
from code_api.accounts.access import member, studio
from code_api.accounts.roles import Role
from code_api.config.limits import MAX_GOALS
from code_api.content import live
from code_api.content.models import Region
from code_api.errors import Message
from code_api.studio import requests, titles
from code_api.studio.models import ContentRequest, RequestDecision, RequestSubmission

CHANGED = "The request queue changed while sending; try again."
public = Router(tags=["requests"])
staff = Router(tags=["studio"], auth=studio(Role.AUTHOR))


class RequestIn(Schema):
    request_id: UUID
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(min_length=1, max_length=4000)
    missing_node_id: str | None = Field(default=None, max_length=100)
    route_goals: list[str] = Field(default_factory=list, max_length=MAX_GOALS)


class ReceiptOut(Schema):
    receipt: UUID
    title: str
    state: str
    reason: str
    node_id: str


class DecisionOut(Schema):
    action: str
    reason: str
    actor: str
    version: int
    created_at: datetime


class EarlierOut(Schema):
    public_id: UUID
    state: str
    reason: str


class ContentRequestOut(Schema):
    public_id: UUID
    title: str
    description: str
    state: str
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
    request_type: str
    suggestions: list[dict[str, Any]]
    grouping_state: str
    merged_request: UUID | None
    blocked_routes: list[list[str]]
    earlier: EarlierOut | None


class DecisionIn(Schema):
    identity: UUID
    version: int = Field(ge=1)
    action: Literal["accept", "decline", "merge", "snooze", "resume"]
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


def grouping(item: ContentRequest) -> str:
    """The grouping state as a reader sees it: one no worker finished in two minutes is
    unavailable. Reads never write it (#509)."""
    since = item.grouping_started_at or item.created_at
    if item.grouping_state in {"pending", "running"} and since < timezone.now() - timedelta(
        minutes=2
    ):
        return "unavailable"
    return item.grouping_state


def loaded(items: QuerySet[ContentRequest]) -> QuerySet[ContentRequest]:
    """Requests with everything `out` reads, in a fixed number of queries."""
    return items.select_related("merged_request", "earlier").prefetch_related(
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
        state=earlier.state,
        reason=declines[-1].reason if declines else "",
    )


def out(item: ContentRequest) -> ContentRequestOut:
    submissions = list(item.submissions.all())
    return ContentRequestOut(
        public_id=item.public_id,
        title=item.title,
        description=item.description,
        state=item.state,
        version=item.version,
        asked=max(1, len(submissions)),
        created_at=item.created_at,
        updated_at=item.updated_at,
        snoozed_until=item.snoozed_until,
        merged_node_id=item.merged_node_id,
        decisions=[
            DecisionOut(
                action=d.action,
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
        request_type=item.request_type,
        suggestions=item.suggestions,
        grouping_state=grouping(item),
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
        state=item.state
        if item.draft is None
        else {
            "open": "implementing",
            "submitted": "drafted",
            "approved": "approved",
            "landed": "live",
            "discarded": "discarded",
        }.get(item.draft.state, item.state),
        reason=last.reason if last and item.state == "declined" else "",
        node_id=item.merged_node_id,
    )


def intake(title: str, description: str, kind: str) -> tuple[ContentRequest, bool]:
    """The live request for this title, or a fresh one linked to the last declined one (D3)."""
    key = titles.key(title)
    live = ContentRequest.objects.filter(grouping_key=key).exclude(state="declined")
    found = live.first()
    if found is not None:
        return found, False
    earlier = (
        ContentRequest.objects.filter(grouping_key=key, state="declined")
        .order_by("-updated_at", "-pk")
        .first()
    )
    try:
        with transaction.atomic():
            made = ContentRequest.objects.create(
                grouping_key=key,
                title=title,
                description=description,
                request_type=kind,
                earlier=earlier,
            )
        return made, True
    except IntegrityError:
        # Another ask opened it first; theirs is the live one.
        return live.get(), False


@public.post("", response={200: ReceiptOut, 409: Message, 422: Message, 429: Message})
def submit(request: HttpRequest, body: RequestIn) -> Any:
    rates.limit(request, "requests")
    title, description = body.title.strip(), body.description.strip()
    if not title or not description:
        raise requests.BadRequest("Write a title and description.")
    if body.missing_node_id and (
        body.missing_node_id not in body.route_goals or body.missing_node_id in live.current().nodes
    ):
        raise requests.BadRequest("Name a missing node from the attempted route.")
    if any(len(goal) > 200 for goal in body.route_goals):
        raise requests.BadRequest("Route goal IDs must fit within 200 characters.")
    with transaction.atomic():
        prior = RequestSubmission.objects.filter(idempotency_key=body.request_id).first()
        if prior is not None:
            if prior.title != title or prior.description != description:
                raise requests.BadRequest("Use a new id for a new request.")
            return receipt_out(prior)
        item, created = intake(title, description, "node" if body.missing_node_id else "goal")
        if created:
            from code_api.studio.request_grouping import schedule

            schedule(str(item.public_id))
        chain_ids = [item.pk]
        walker = item
        while walker.merged_request is not None:
            walker = walker.merged_request
            chain_ids.append(walker.pk)
        locked = {
            row.pk: row
            for row in ContentRequest.objects.select_for_update()
            .filter(pk__in=chain_ids)
            .order_by("pk")
        }
        item = locked[item.pk]
        while item.merged_request_id is not None:
            if item.merged_request_id not in locked:
                raise requests.RequestError(CHANGED)
            item = locked[item.merged_request_id]
        if item.state == "declined":
            # Declined between the lookup and the lock: the next try opens a fresh request.
            raise requests.RequestError(CHANGED)
        submission, made = RequestSubmission.objects.get_or_create(
            idempotency_key=body.request_id,
            defaults={
                "request": item,
                "title": title,
                "description": description,
                "route_goals": sorted(set(body.route_goals)) if body.missing_node_id else [],
            },
        )
        if not made and (submission.title != title or submission.description != description):
            raise requests.BadRequest("Use a new id for a new request.")
        return receipt_out(submission)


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
    state: str = "",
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
        items = items.filter(state=state[:16])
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
            state__in=["requested", "snoozed"]
        )
    return [out(item) for item in loaded(items)[max(0, offset) : max(0, offset) + 100]]


@staff.get("/facets", response=RequestFacetsOut)
def facets(request: HttpRequest) -> Any:
    return RequestFacetsOut(
        states={
            row["state"]: row["count"]
            for row in ContentRequest.objects.values("state").annotate(count=Count("pk"))
        },
        regions=[
            {"id": region.id, "name": region.name} for region in Region.objects.order_by("position")
        ],
        total=ContentRequest.objects.count(),
    )


@staff.post("/region", response={200: list[ContentRequestOut], 409: Message})
def assign_region(request: HttpRequest, body: RequestRegionIn) -> Any:
    by = member(request)
    with transaction.atomic():
        requests.lock_once([item.identity for item in body.items])
        return [
            out(requests.set_region(item.identity, item.version, body.region, by=by))
            for item in body.items
        ]


@staff.post("/{identity}/grouping", response={200: ContentRequestOut, 409: Message})
def group(request: HttpRequest, identity: UUID) -> Any:
    from code_api.studio.request_grouping import schedule

    with transaction.atomic():
        item = (
            ContentRequest.objects.select_for_update()
            .filter(public_id=identity, state__in=["requested", "snoozed"])
            .first()
        )
        if item is None:
            raise requests.RequestError("Choose a request still awaiting triage.")
        if grouping(item) != "running":
            item.grouping_state = "pending"
            item.grouping_started_at = timezone.now()
            item.save(update_fields=["grouping_state", "grouping_started_at"])
            schedule(str(item.public_id))
    return out(item)


@staff.post("/decisions", response={200: list[ContentRequestOut], 409: Message})
def decisions(request: HttpRequest, body: BulkIn) -> Any:
    by = member(request)
    with transaction.atomic():
        requests.lock_once(
            [decision.identity for decision in body.decisions],
            *[d.target_request for d in body.decisions if d.target_request is not None],
        )
        changed = [
            requests.decide(
                decision.identity,
                decision.action,
                expected_version=decision.version,
                by=by,
                reason=decision.reason,
                node_id=decision.node_id,
                target_request=decision.target_request,
                until=decision.until,
            )
            for decision in body.decisions
        ]
        return [out(item) for item in changed]
