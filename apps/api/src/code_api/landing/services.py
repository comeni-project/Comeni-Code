"""The content repository: approved drafts land in `main`, and the index follows `main` (M4.6 spec,
M4L.3–M4L.5; M4.7, M4F.3–M4F.5). Other apps use only the names in `__all__`. A landing's state is
written only by `_set`."""

from collections.abc import Mapping, Sequence
from typing import ClassVar

from code_api.drafts.services import Draft, DraftPart
from code_api.landing import _github
from code_api.landing._batch import (
    STUCK_AFTER,
    AlreadyLanding,
    BatchFails,
    EmptyBatch,
    NeedsDrafts,
    NoSuchLanding,
    NotApproved,
    NotConfigured,
    NotFailed,
    Ready,
    changes,
    close,
    get,
    land,
    landed,
    listed,
    live,
    may,
    provenance,
    ready,
    refuse_unconfigured,
    run,
    start,
    watch,
    watch_landings,
)
from code_api.landing._follow import (
    FOLLOW_LOCK,
    MAIN_KEY,
    FolderSource,
    GitHubSource,
    PackageSource,
    configured_source,
    follow,
    follow_main,
    mark_landed,
)
from code_api.landing._github import GitHub, GitHubError, Pull, PullState, forget_tokens, reaches
from code_api.landing._packages import ASKED_KEY
from code_api.landing.apps import FOLLOW_SECONDS
from code_api.landing.models import Landing, LandingDraft, LandingState

__all__ = [
    "ASKED_KEY",
    "FOLLOW_LOCK",
    "FOLLOW_SECONDS",
    "MAIN_KEY",
    "STUCK_AFTER",
    "AlreadyLanding",
    "BatchFails",
    "EmptyBatch",
    "FolderSource",
    "GitHub",
    "GitHubError",
    "GitHubSource",
    "Landing",
    "LandingDraft",
    "LandingState",
    "LiveLanding",
    "NeedsDrafts",
    "NoSuchLanding",
    "NotApproved",
    "NotConfigured",
    "NotFailed",
    "PackageSource",
    "Pull",
    "PullState",
    "Ready",
    "changes",
    "close",
    "configured_source",
    "follow",
    "follow_main",
    "forget_tokens",
    "from_settings",
    "get",
    "land",
    "landed",
    "listed",
    "live",
    "mark_landed",
    "may",
    "provenance",
    "ready",
    "reaches",
    "refuse_unconfigured",
    "repository",
    "run",
    "start",
    "watch",
    "watch_landings",
]


class LiveLanding(DraftPart):
    """The live landing each draft is in, on its page and in lists (M4.6 spec, M4L.5)."""

    field: ClassVar[str] = "landing"

    def fill(self, drafts: Sequence[Draft]) -> Mapping[int, object]:
        return {key: made.public_id for key, made in live(list(drafts)).items()}


def repository() -> str | None:
    """Where lessons land now; None while GitHub is not connected (read at call time)."""
    return _github.repository()


def from_settings() -> GitHub | None:
    """The GitHub App's client, or None when it is not configured (read at call time)."""
    return _github.from_settings()
