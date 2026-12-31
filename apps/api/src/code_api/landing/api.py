"""Landing's routes (M4.6 spec, M4L.5): an operator asks for a landing, reads it, closes it; and
what the team sees of the index (M4.7 spec, M4F.5)."""

from datetime import datetime
from uuid import UUID

from django.core.cache import cache
from django.http import HttpRequest
from ninja import Router, Schema, Status

from code_api.accounts.access import member, studio
from code_api.accounts.schemas import MemberOut
from code_api.accounts.services import Role
from code_api.content import services as content
from code_api.content import services as live
from code_api.content.services import IndexBuild
from code_api.drafts import services as drafts
from code_api.errors import Message
from code_api.landing import _link
from code_api.landing import services as landing
from code_api.landing.schemas import (
    BuildOut,
    FileChangeOut,
    GitHubIn,
    GitHubOut,
    IndexOut,
    LandingEntryOut,
    LandingOut,
    LinkTargetOut,
    MadeAppIn,
    NewAppIn,
    NewAppOut,
    ReadyDraftOut,
    RegionChoiceOut,
)
from code_api.landing.services import MAIN_KEY, Landing, LandingState

router = Router(tags=["studio"], auth=studio(Role.OPERATOR))


class LandingIn(Schema):
    drafts: list[UUID]


def landing_out(made: Landing, now: str | None) -> LandingOut:
    """`now` is the repository GitHub is connected to, read once for a list."""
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
        connected=landing.reaches(made.repository, now),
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
            for entry in made.batch_entries.all()
        ],
    )


@router.post(
    "",
    response={202: LandingOut, 404: Message, 409: Message, 422: Message, 503: Message},
    summary="Land a batch of approved drafts",
)
def start(request: HttpRequest, body: LandingIn) -> Status[LandingOut]:
    batch = [drafts.get(public_id) for public_id in dict.fromkeys(body.drafts)]  # once, in order
    return Status(202, landing_out(landing.start(batch, by=member(request)), landing.repository()))


@router.get("", response=list[LandingOut], summary="The landings, newest first")
def landings(request: HttpRequest) -> list[LandingOut]:
    now = landing.repository()
    return [landing_out(made, now) for made in landing.listed()]


# Before `/{public_id}`, so `ready` is never read as a landing's id.
@router.get("/ready", response=list[ReadyDraftOut], summary="Approved drafts no landing holds")
def ready_drafts(request: HttpRequest) -> list[ReadyDraftOut]:
    return [
        ReadyDraftOut(
            public_id=one.draft.public_id,
            node_id=one.draft.node_id,
            folder=one.folder,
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
    return landing_out(landing.get(public_id), landing.repository())


@router.post(
    "/{public_id}/close",
    response={200: LandingOut, 404: Message, 409: Message, 502: Message},
    summary="Close a failed landing",
)
def close(request: HttpRequest, public_id: UUID) -> LandingOut:
    made = landing.close(landing.get(public_id))
    return landing_out(made, landing.repository())


# ── The index main holds (M4.7 spec, M4F.5) ──

index_router = Router(tags=["studio"], auth=studio(Role.AUTHOR))


def _out(build: IndexBuild | None) -> BuildOut | None:
    if build is None:
        return None
    return BuildOut(
        commit=build.commit,
        digest=build.digest,
        outcome=build.outcome,
        node_count=build.node_count,
        created_at=build.created_at,
        problems=list(build.problems),
    )


@index_router.get("", response=IndexOut, summary="The index and main")
def index(request: HttpRequest) -> IndexOut:
    live, latest = content.applied(), content.latest()
    seen = cache.get(MAIN_KEY) or {}
    head = seen.get("head")
    checked = seen.get("checked_at")
    return IndexOut(
        live=_out(live),
        latest=_out(latest),
        main_head=head,
        checked_at=None if checked is None else datetime.fromisoformat(checked),
        behind=head is not None and (live is None or live.commit != head),
        follow_seconds=landing.FOLLOW_SECONDS,
        regions=[RegionChoiceOut(id=region.id, name=region.name) for region in content.regions()],
    )


@index_router.get("/nodes", response=list[LinkTargetOut], summary="The nodes a link may name")
def link_targets(request: HttpRequest) -> list[LinkTargetOut]:
    """Every indexed node, and each live draft of a node the index does not have that still
    reads, its title from its latest revision; by id (M6.1 spec, M6LD.4)."""
    found = {
        node_id: LinkTargetOut(id=node_id, title=node.title, draft=False)
        for node_id, node in live.current().nodes.items()
    }
    for node_id, (_, node) in drafts.live_nodes().items():
        if node_id not in found:
            found[node_id] = LinkTargetOut(id=node_id, title=node.title, draft=True)
    return [found[node_id] for node_id in sorted(found)]


# ── The GitHub App, on the Settings page (settings 1, S5 to S10) ──

github_router = Router(tags=["studio"], auth=studio(Role.OPERATOR))
REFUSED = {200: GitHubOut, 409: Message, 422: Message, 502: Message}


@github_router.get("", response=GitHubOut, summary="The GitHub App Studio lands as")
def read_github(request: HttpRequest) -> GitHubOut:
    return _link.state()


@github_router.put("", response=REFUSED, summary="Link a GitHub App by its id and key")
def link_github(request: HttpRequest, body: GitHubIn) -> GitHubOut:
    return _link.link(body.app_id, body.key, body.repository, by=member(request))


@github_router.delete(
    "", response={200: GitHubOut, 409: Message}, summary="Forget the linked GitHub App"
)
def unlink_github(request: HttpRequest) -> GitHubOut:
    return _link.unlink()


@github_router.post("/check", response=REFUSED, summary="Ask GitHub about the App again")
def check_github(request: HttpRequest) -> GitHubOut:
    return _link.check()


@github_router.post(
    "/new",
    response={200: NewAppOut, 409: Message, 422: Message, 502: Message},
    summary="What to send GitHub to make a new App",
)
def new_github(request: HttpRequest, body: NewAppIn) -> NewAppOut:
    return _link.begin(body.repository, request.session)


@github_router.post("/made", response=REFUSED, summary="Link the App just made on GitHub")
def made_github(request: HttpRequest, body: MadeAppIn) -> GitHubOut:
    return _link.made(body.code, body.state, request.session, by=member(request))
