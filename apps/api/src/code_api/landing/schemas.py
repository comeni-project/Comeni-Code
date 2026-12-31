"""What the API sends of a landing, and of the index main holds (M4.6 spec, M4L.5; M4.7, M4F.5)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Schema

from code_api.accounts.schemas import MemberOut
from code_api.landing.models import LandingState

# ── Landing (M4.6 spec, M4L.5) ──────────────────────────────────────────────────────────────────


class LandingEntryOut(Schema):
    draft: UUID
    node_id: str
    revision: int
    live: bool
    dropped_code: str
    dropped_reason: str


class LandingOut(Schema):
    public_id: UUID
    state: LandingState
    started_by: MemberOut | None
    started_at: datetime
    main_head: str
    branch: str
    pull_number: int | None
    pull_url: str
    reason: str
    connected: bool  # GitHub is connected to the repository it began in
    landed: bool  # merged, and every draft it kept is in the index (M4.9c, M4LS.1)
    entries: list[LandingEntryOut]


class FileChangeOut(Schema):
    file: str  # node, body or exam
    change: str  # new, changed or removed


class ReadyDraftOut(Schema):
    """An approved draft no landing holds, as Land lists it (M4.9c spec, M4LS.1)."""

    public_id: UUID
    node_id: str
    folder: str
    revision: int
    region: str  # its name; empty when the draft no longer reads against the index
    approved_by: MemberOut | None
    self_approved: bool
    files: list[FileChangeOut]  # only the files that change, in node, body, exam order
    needs: list[str]  # live drafts of new nodes its links name: land them with it (M6LD.3)


class LinkTargetOut(Schema):
    """A node a link may name: a landed node, or a live draft of a new one (M6.1 spec, M6LD.4)."""

    id: str
    title: str
    draft: bool


# ── The index (M4.7 spec, M4F.5) ────────────────────────────────────────────────────────────────


class BuildOut(Schema):
    commit: str
    digest: str
    outcome: str
    node_count: int
    created_at: datetime
    problems: list[str]


class RegionChoiceOut(Schema):
    id: str
    name: str


class IndexOut(Schema):
    live: BuildOut | None
    latest: BuildOut | None
    main_head: str | None
    checked_at: datetime | None
    behind: bool
    follow_seconds: int  # how often the worker follows main (FOLLOW_SECONDS)
    # The regions a node can be in, in regions.yaml's order, for the workbench (M4K.6).
    regions: list[RegionChoiceOut]


# ── The GitHub App, on the Settings page (settings 1, S5 to S10) ────────────────────────────────


class GitHubProblemOut(Schema):
    says: str
    fix: str
    link: str
    stops: bool  # false: it lands, but something is not as it should be


class GitHubOut(Schema):
    """The App, never its key: only the fingerprint GitHub lists it by."""

    status: Literal["off", "waiting", "on"]  # waiting: linked, and something still stops it
    locked: bool  # set in `.env`, which wins
    app_id: str | None = None
    name: str | None = None
    page: str | None = None
    fingerprint: str | None = None
    repository: str  # where lessons land; with no App, the one offered
    problems: list[GitHubProblemOut]
    checked_at: datetime | None = None


class GitHubIn(Schema):
    app_id: str
    key: str  # the key file's text
    repository: str


class NewAppIn(Schema):
    repository: str


class NewAppOut(Schema):
    """What the browser posts to GitHub to make the App."""

    action: str
    manifest: str


class MadeAppIn(Schema):
    code: str
    state: str
