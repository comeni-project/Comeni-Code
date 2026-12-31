"""Connecting text over a route, and named tracks (M7): a learner reads a track's text; a reviewer
writes, rewrites and approves it, and publishes a track."""

from typing import Annotated, Any, Literal
from uuid import UUID

from django.db import transaction
from django.db.models import prefetch_related_objects
from django.http import HttpRequest
from ninja import Router, Schema
from pydantic import AfterValidator, ConfigDict, Field

from code_api import rates
from code_api.accounts.access import member, studio
from code_api.accounts.services import Role
from code_api.config.limits import MAX_GOALS
from code_api.content import services as reads
from code_api.content.schemas import ExploreTopicOut, RouteOut
from code_api.errors import Message
from code_api.jobs.services import JobWord
from code_api.sorting import by_name
from code_api.tracks import services as connecting
from code_api.tracks import services as tracks
from code_api.tracks.services import (
    NamedTrack,
    RouteBundle,
    TextAction,
    TextKind,
    TextOrigin,
    TextState,
)

router = Router(tags=["content"])


class ConnectIn(Schema):
    """Goals only: a learner's known nodes are never sent (decisions spec D1)."""

    model_config = ConfigDict(extra="forbid")
    goals: list[Annotated[str, Field(max_length=200)]] = Field(min_length=1, max_length=MAX_GOALS)


class RouteClaimOut(Schema):
    id: str
    title: str
    claim: str


class TextContextOut(Schema):
    key: str
    kind: TextKind
    claims: list[RouteClaimOut]
    goals: list[RouteClaimOut]


class RouteTextOut(Schema):
    key: str
    kind: TextKind
    text: str
    # Its review state, or flagged with its bundle (its route changed).
    state: TextState | Literal["flagged"]
    version: int
    flags: list[str]
    origin: TextOrigin
    context: TextContextOut


class RouteBundleOut(Schema):
    public_id: UUID
    # Its generation's word, or flagged once the route it was written for has changed.
    state: JobWord | Literal["flagged"]
    code: str
    goals: list[str]
    texts: list[RouteTextOut]


def out(bundle: RouteBundle, route: RouteOut | None) -> RouteBundleOut:
    """The bundle as served; `route` is its route as woven now (`connecting.woven`)."""
    valid = connecting.matches(bundle, route)
    return RouteBundleOut(
        public_id=bundle.public_id,
        state=bundle.state if valid else "flagged",
        code=bundle.code,
        goals=bundle.snapshot["goals"],
        texts=[
            RouteTextOut(
                key=item.key,
                kind=TextKind(item.kind),
                text=item.text if valid else "",
                state=TextState(item.state) if valid else "flagged",
                version=item.version,
                flags=item.flags,
                origin=TextOrigin(item.origin),
                context=item.context,
            )
            for item in bundle.connecting_texts.all()
        ],
    )


@router.post("", response={200: RouteBundleOut, 404: Message, 429: Message})
def create(request: HttpRequest, body: ConnectIn) -> RouteBundleOut:
    rates.limit(request, "route-text")
    bundle = connecting.request(body.goals)
    return out(bundle, *connecting.woven([bundle]))


@router.get("/{identity}", response={200: RouteBundleOut, 404: Message})
def read(request: HttpRequest, identity: UUID) -> RouteBundleOut:
    bundle = connecting.get(identity)
    return out(bundle, *connecting.woven([bundle]))


# ── Tracks ──

public = Router(tags=["content"])
CATALOGUE = 100  # the most named tracks the catalogue reads at once
staff = Router(tags=["studio"], auth=studio(Role.REVIEWER))


class NamedTrackOut(Schema):
    public_id: UUID
    name: str
    goals: list[str]
    bundle_id: UUID


class ExploreOut(Schema):
    topics: list[ExploreTopicOut]
    tracks: list[NamedTrackOut]


class WeaveReviewOut(Schema):
    bundle: RouteBundleOut
    route: RouteOut | None
    snapshot: dict[str, Any]
    eligible: bool
    history: list[dict[str, Any]]


def _reviewed(action: TextAction) -> TextAction:
    if action not in tracks.REVIEWED:
        raise ValueError("Choose approve, edit or rewrite.")
    return action


class TextDecisionIn(Schema):
    key: str = Field(max_length=240)
    version: int = Field(ge=1)
    action: Annotated[TextAction, AfterValidator(_reviewed)]
    text: str = Field(default="", max_length=1000)
    note: str = Field(default="", max_length=4000)


class PublishTrackIn(Schema):
    name: str = Field(min_length=1, max_length=120)


def track_out(track: NamedTrack) -> NamedTrackOut:
    return NamedTrackOut(
        public_id=track.public_id,
        name=track.name,
        goals=track.bundle.snapshot["goals"],
        bundle_id=track.bundle.public_id,
    )


def review_out(bundle: RouteBundle) -> WeaveReviewOut:
    # Its texts, their events and who made them, read once for every part of the page below.
    prefetch_related_objects([bundle], "connecting_texts__events__actor")
    (route,) = connecting.woven([bundle])
    data = out(bundle, route)
    # Staff can inspect the old snapshot and prose; learners never receive stale prose.
    items = {item.key: item for item in bundle.connecting_texts.all()}
    for item in data.texts:
        item.text = items[item.key].text
    return WeaveReviewOut(
        bundle=data,
        route=route,
        snapshot=bundle.snapshot,
        eligible=tracks.eligible(bundle, route),
        history=[
            {
                "key": item.key,
                "actor": event.actor.name if event.actor else "Former member",
                "action": event.action,
                "version": event.version,
                "note": event.note,
                "text": event.body,
            }
            for item in bundle.connecting_texts.all()
            for event in item.events.all()
        ],
    )


@public.get("", response={200: ExploreOut, 503: Message}, summary="Every topic and every track")
def explore(request: HttpRequest) -> Any:
    """What there is to learn (M8.9 spec, X5); what is known of it is added in the browser."""
    topics = reads.explore()
    if not topics:
        reads.require_built()
    return ExploreOut(topics=topics, tracks=catalogue())


def catalogue() -> list[NamedTrackOut]:
    shelf = list(
        NamedTrack.objects.select_related("bundle__job")
        .prefetch_related("bundle__connecting_texts")
        .order_by(by_name())[:CATALOGUE]
    )
    if not shelf:
        return []  # weaving none would still load the index
    routes = connecting.woven([track.bundle for track in shelf])
    return [
        track_out(track)
        for track, route in zip(shelf, routes, strict=True)
        if tracks.eligible(track.bundle, route)
    ]


@staff.get("", response=list[RouteBundleOut])
def queue(request: HttpRequest) -> Any:
    bundles = list(
        RouteBundle.objects.select_related("job")
        .prefetch_related("connecting_texts")
        .order_by("-pk")[:100]
    )
    routes = connecting.woven(bundles)
    return [out(bundle, route) for bundle, route in zip(bundles, routes, strict=True)]


@staff.get("/{identity}", response={200: WeaveReviewOut, 404: Message}, summary="Read")
def read_weave(request: HttpRequest, identity: UUID) -> WeaveReviewOut:
    return review_out(connecting.get(identity))


@staff.post(
    "/{identity}/review",
    response={200: WeaveReviewOut, 403: Message, 404: Message, 409: Message},
)
def review(request: HttpRequest, identity: UUID, body: TextDecisionIn) -> WeaveReviewOut:
    by = member(request)
    if body.action == "rewrite":
        bundle = connecting.get(identity)
        tracks.rewrite(bundle, body.key, expected=body.version, by=by, note=body.note)
        return review_out(bundle)
    with transaction.atomic():
        bundle = tracks.held(identity)
        tracks.review_text(
            bundle,
            body.key,
            body.action,
            expected=body.version,
            by=by,
            text=body.text,
            note=body.note,
        )
    return review_out(bundle)


@staff.post("/{identity}/refresh", response={200: WeaveReviewOut, 404: Message})
def refresh(request: HttpRequest, identity: UUID) -> WeaveReviewOut:
    old = connecting.get(identity)
    return review_out(connecting.request(old.snapshot["goals"], retry=True))


@staff.post(
    "/{identity}/publish",
    response={200: NamedTrackOut, 403: Message, 404: Message, 409: Message},
)
def publish(request: HttpRequest, identity: UUID, body: PublishTrackIn) -> NamedTrackOut:
    with transaction.atomic():
        return track_out(tracks.publish(tracks.held(identity), body.name, by=member(request)))
