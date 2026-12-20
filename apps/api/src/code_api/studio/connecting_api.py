"""Learner-facing optional route text; no model is called on a route GET."""

from typing import Annotated
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema
from pydantic import ConfigDict, Field

from code_api import rates
from code_api.config.limits import MAX_GOALS
from code_api.content.schemas import RouteOut
from code_api.errors import Message
from code_api.studio import connecting
from code_api.studio.models import RouteBundle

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
    kind: str
    claims: list[RouteClaimOut]
    goals: list[RouteClaimOut]


class RouteTextOut(Schema):
    key: str
    kind: str
    text: str
    state: str
    version: int
    flags: list[str]
    origin: str
    context: TextContextOut


class RouteBundleOut(Schema):
    public_id: UUID
    state: str
    code: str
    goals: list[str]
    texts: list[RouteTextOut]


def out(bundle: RouteBundle, route: RouteOut | None) -> RouteBundleOut:
    """The bundle as served; `route` is its route as woven now (`connecting.woven`)."""
    valid = connecting.matches(bundle, route)
    state = connecting.state(bundle)
    return RouteBundleOut(
        public_id=bundle.public_id,
        state=state if valid else "flagged",
        code="CA0602" if state != bundle.state else bundle.code,
        goals=bundle.snapshot["goals"],
        texts=[
            RouteTextOut(
                key=item.key,
                kind=item.kind,
                text=item.text if valid else "",
                state=item.state if valid else "flagged",
                version=item.version,
                flags=item.flags,
                origin=item.origin,
                context=item.context,
            )
            for item in bundle.texts.all()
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
