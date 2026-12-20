"""Landing's routes (M4.6 spec, M4L.5): an operator asks for a landing, reads it, closes it."""

from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema, Status

from code_api.accounts.access import member, studio
from code_api.accounts.api import MemberOut
from code_api.accounts.roles import Role
from code_api.errors import Message
from code_api.studio import github, landing
from code_api.studio.models import Landing, LandingState
from code_api.studio.schemas import (
    FileChangeOut,
    LandingEntryOut,
    LandingOut,
    ReadyDraftOut,
)

router = Router(tags=["studio"], auth=studio(Role.OPERATOR))


class LandingIn(Schema):
    drafts: list[UUID]


def landing_out(made: Landing) -> LandingOut:
    return LandingOut(
        public_id=made.public_id,
        state=LandingState(made.state),
        started_by=None if made.started_by is None else MemberOut.of(made.started_by),
        started_at=made.started_at,
        main_head=made.main_head,
        branch=made.branch,
        pull_number=made.pull_number,
        pull_url=made.pull_url,
        reason=made.reason,
        landed=landing.landed(made),
        entries=[
            LandingEntryOut(
                draft=entry.draft.public_id,
                node_id=entry.draft.node_id,
                revision=entry.revision,
                live=entry.live,
                dropped_code=entry.dropped_code,
                dropped_reason=entry.dropped_reason,
            )
            for entry in made.entries.select_related("draft").order_by("draft__node_id")
        ],
    )


@router.post(
    "",
    response={202: LandingOut, 404: Message, 409: Message, 422: Message, 503: Message},
    summary="Land a batch of approved drafts",
)
def start(request: HttpRequest, body: LandingIn) -> Status[LandingOut]:
    return Status(202, landing_out(landing.start(body.drafts, by=member(request))))


@router.get("", response=list[LandingOut], summary="The landings, newest first")
def landings(request: HttpRequest) -> list[LandingOut]:
    return [landing_out(made) for made in Landing.objects.order_by("-started_at", "-id")]


# Before `/{public_id}`, so `ready` is never read as a landing's id.
@router.get("/ready", response=list[ReadyDraftOut], summary="Approved drafts no landing holds")
def ready_drafts(request: HttpRequest) -> list[ReadyDraftOut]:
    return [
        ReadyDraftOut(
            public_id=one.draft.public_id,
            node_id=one.draft.node_id,
            folder=one.draft.folder,
            revision=one.revision,
            region=one.region,
            approved_by=None if one.approval.by is None else MemberOut.of(one.approval.by),
            self_approved=one.approval.self_approved,
            files=[FileChangeOut(file=name, change=change) for name, change in one.files],
            needs=one.needs,
        )
        for one in landing.ready()
    ]


@router.get("/{public_id}", response={200: LandingOut, 404: Message}, summary="A landing")
def read(request: HttpRequest, public_id: UUID) -> LandingOut:
    return landing_out(landing.get(public_id))


@router.post(
    "/{public_id}/close",
    response={200: LandingOut, 404: Message, 409: Message, 502: Message, 503: Message},
    summary="Close a failed landing",
)
def close(request: HttpRequest, public_id: UUID) -> LandingOut:
    made = landing.get(public_id)
    client = github.from_settings()
    if client is None:
        raise landing.NotConfigured()
    return landing_out(landing.close(made, client))
