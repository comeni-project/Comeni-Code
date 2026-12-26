"""S9 reviewer controls, and Explore: every topic and the currently eligible named tracks."""

from typing import Any, Literal
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema
from pydantic import Field

from code_api.accounts.access import member, studio
from code_api.accounts.roles import Role
from code_api.content import reads
from code_api.content.schemas import ExploreTopicOut, RouteOut
from code_api.errors import Message
from code_api.studio import connecting, tracks
from code_api.studio.connecting_api import RouteBundleOut, out
from code_api.studio.models import NamedTrack, RouteBundle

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


class TextDecisionIn(Schema):
    key: str = Field(max_length=240)
    version: int = Field(ge=1)
    action: Literal["approve", "edit", "rewrite"]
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
    (route,) = connecting.woven([bundle])
    data = out(bundle, route)
    # Staff can inspect the old snapshot and prose; learners never receive stale prose.
    items = {item.key: item for item in bundle.texts.all()}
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
            for item in bundle.texts.all()
            for event in item.events.select_related("actor")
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
        .prefetch_related("bundle__texts")
        .order_by("name")[:CATALOGUE]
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
        RouteBundle.objects.select_related("job").prefetch_related("texts").order_by("-pk")[:100]
    )
    routes = connecting.woven(bundles)
    return [out(bundle, route) for bundle, route in zip(bundles, routes, strict=True)]


@staff.get("/{identity}", response={200: WeaveReviewOut, 404: Message})
def read(request: HttpRequest, identity: UUID) -> WeaveReviewOut:
    return review_out(connecting.get(identity))


@staff.post("/{identity}/review", response={200: WeaveReviewOut, 403: Message, 409: Message})
def review(request: HttpRequest, identity: UUID, body: TextDecisionIn) -> WeaveReviewOut:
    by = member(request)
    if body.action == "rewrite":
        tracks.rewrite(identity, body.key, body.version, by=by, note=body.note)
    else:
        tracks.review(
            identity, body.key, body.version, body.action, by=by, text=body.text, note=body.note
        )
    return review_out(connecting.get(identity))


@staff.post("/{identity}/refresh", response={200: WeaveReviewOut, 404: Message})
def refresh(request: HttpRequest, identity: UUID) -> WeaveReviewOut:
    old = connecting.get(identity)
    return review_out(connecting.request(old.snapshot["goals"], retry=True))


@staff.post("/{identity}/publish", response={200: NamedTrackOut, 403: Message, 409: Message})
def publish(request: HttpRequest, identity: UUID, body: PublishTrackIn) -> NamedTrackOut:
    return track_out(tracks.publish(identity, body.name, by=member(request)))
