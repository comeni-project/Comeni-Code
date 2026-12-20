"""Learner-facing optional route text; no model is called on a route GET."""

from typing import Any
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema, Status
from pydantic import ConfigDict, Field

from code_api.config.limits import MAX_GOALS
from code_api.content.schemas import Message, RouteOut
from code_api.studio import connecting
from code_api.studio.models import RouteBundle
from code_api.studio.request_api import limited

router = Router(tags=["content"])


class ConnectIn(Schema):
    """Goals only: a learner's known nodes are never sent (decisions spec D1)."""

    model_config = ConfigDict(extra="forbid")
    goals: list[str] = Field(min_length=1, max_length=MAX_GOALS)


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
def create(request: HttpRequest, body: ConnectIn) -> Any:
    if limited(request, "route-text"):
        return Status(429, Message(code="CA0601", detail="Too many requests; try again later."))
    if any(len(value) > 200 for value in body.goals):
        return Status(404, Message(code="CA0602", detail="A route topic id is too long."))
    try:
        bundle = connecting.request(body.goals)
        return out(bundle, *connecting.woven([bundle]))
    except LookupError:
        return Status(404, Message(code="CA0602", detail="A goal is not in the current index."))


@router.get("/{identity}", response={200: RouteBundleOut, 404: Message})
def read(request: HttpRequest, identity: UUID) -> Any:
    bundle = RouteBundle.objects.filter(public_id=identity).first()
    if bundle is None:
        return Status(404, Message(code="CA0602", detail="No connecting-text bundle has that id."))
    return out(bundle, *connecting.woven([bundle]))
