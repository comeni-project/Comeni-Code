"""The index follows its source of content (M4.7 spec, M4F.1–M4F.2; self-hosting part 4, P5–P6).

One method, `follow(source)`, a reconciler: what should be (the best the source has that this code
can read) against what is (the live build); build if they differ; then mark landed. Only where
content comes from varies: `GitHubSource` reads main through the app, `PackageSource` the published
packages this site keeps, `FolderSource` a local folder; `configured_source()` picks one from the
settings. Each round is safe to repeat.
"""

import logging
import tempfile
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Protocol

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction
from django.utils import timezone

from code_api.content import services as content
from code_api.content.services import IndexBuild, rebuild_index, refresh_index
from code_api.drafts import services as drafts
from code_api.installation import services as installation
from code_api.landing import _github
from code_api.landing._github import GitHub, GitHubError
from code_api.landing._packages import BY_HAND, ask
from code_api.landing.models import Landing
from code_api.site import authoring

log = logging.getLogger(__name__)
FOLLOW_LOCK = 5_172_032
MAIN_KEY = "studio:follow:main"


@dataclass(frozen=True)
class Wanted:
    """Content a source could give: its commit, unknown for a plain folder, and a package's
    version."""

    commit: str = ""
    version: int | None = None


class Source(Protocol):
    @property
    def kind(self) -> str:
        """Recorded on each build: "github" (main), "package" or "folder"."""
        ...

    def wanted(self, *, now: bool) -> Iterator[Wanted]:
        """What it has, best first, without what this code refused before. The first that builds
        is shown. `now`: a person asked, so ask whoever publishes it too."""
        ...

    def checkout(self, wanted: Wanted) -> AbstractContextManager[Path]: ...
    def contains(self, ancestor: str, commit: str) -> bool: ...


@dataclass(frozen=True)
class FolderSource:
    """A local folder (a development stack, the tests). Its head is unknown unless given, so every
    round reads it, and builds when it changed (#614); nothing lands from it."""

    path: Path
    commit: str = ""
    kind: ClassVar[str] = "folder"

    def wanted(self, *, now: bool) -> Iterator[Wanted]:
        yield Wanted(self.commit)

    @contextmanager
    def checkout(self, wanted: Wanted) -> Iterator[Path]:
        yield self.path

    def contains(self, ancestor: str, commit: str) -> bool:
        return False


@dataclass(frozen=True)
class GitHubSource:
    """main on GitHub, through the app's client: a commit's tarball, unpacked to a temporary
    folder deleted afterwards."""

    client: GitHub
    kind: ClassVar[str] = "github"

    def wanted(self, *, now: bool) -> Iterator[Wanted]:
        """main's head; else its last good build, never another folder's, and not one refused
        since (a stricter validator), which would be fetched every round."""
        head = self.client.head()
        cache.set(MAIN_KEY, {"head": head, "checked_at": timezone.now().isoformat()}, None)
        good = content.applied_from(self.kind)
        for commit in dict.fromkeys([head, *([] if good is None else [good.commit])]):
            if not content.refused(commit):
                yield Wanted(commit)

    @contextmanager
    def checkout(self, wanted: Wanted) -> Iterator[Path]:
        with tempfile.TemporaryDirectory(prefix="code-follow-") as folder:
            yield self.client.tarball(wanted.commit, Path(folder))

    def contains(self, ancestor: str, commit: str) -> bool:
        return self.client.contains(ancestor, commit)


@dataclass(frozen=True)
class PackageSource:
    """The published packages, kept in the database (self-hosting part 4, P6): newer ones come from
    an address, or only by hand when it is None. Nothing lands from them."""

    address: str | None
    kind: ClassVar[str] = content.PACKAGE

    def wanted(self, *, now: bool) -> Iterator[Wanted]:
        if self.address is not None:
            ask(self.address, now=now)
        for package in list(content.packages()):
            if not content.refused(package.commit):
                yield Wanted(package.commit, package.version)

    def checkout(self, wanted: Wanted) -> AbstractContextManager[Path]:
        assert wanted.version is not None
        return content.opened(wanted.version)

    def contains(self, ancestor: str, commit: str) -> bool:
        return False


def configured_source() -> Source | None:
    """The one the settings name (P5; `Env` refuses two): the GitHub App's main, the packages, or a
    folder; else none."""
    client = _github.from_settings()
    if client is not None:
        return GitHubSource(client)
    if not authoring():
        address = installation.get("lessons", "lessons.address")
        return PackageSource(None if address == BY_HAND else address)
    root: Path | None = settings.CODE_CONTENT_ROOT
    return None if root is None else FolderSource(root)


@dataclass(frozen=True)
class Followed:
    build: IndexBuild | None  # the last build this round made; None when nothing was built
    landed: int
    refused: tuple[IndexBuild, ...] = ()  # those tried this round that this code cannot read
    skipped: bool = False  # another follower held the lock


def _live() -> IndexBuild | None:
    return content.applied()


def follow(source: Source, *, again: bool = False, wait: bool = False) -> Followed:
    """One round. `again` builds even what the last attempt was: a person asked. While another
    round runs it is skipped, or with `wait` takes its turn after."""
    with connection.cursor() as cursor:
        if wait:
            cursor.execute("SELECT pg_advisory_lock(%s)", [FOLLOW_LOCK])
        else:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [FOLLOW_LOCK])
            if not cursor.fetchone()[0]:
                return Followed(build=None, landed=0, skipped=True)
    try:
        return _round(source, again)
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [FOLLOW_LOCK])


def _round(source: Source, again: bool) -> Followed:
    build = rebuild_index if again else refresh_index
    built: IndexBuild | None = None
    refused: list[IndexBuild] = []
    for wanted in source.wanted(now=again):
        live = _live()
        if (
            wanted.commit
            and live is not None
            and (live.commit, live.source) == (wanted.commit, source.kind)
        ):
            break
        with source.checkout(wanted) as folder:
            built = build(folder, commit=wanted.commit, source=source.kind, version=wanted.version)
        if built is None or built.outcome == IndexBuild.Outcome.APPLIED:
            break  # None: the latest attempt was this one, applied or a folder still refused
        refused.append(built)
    live = _live()
    landed = 0
    if live is not None and live.commit and live.source == source.kind:
        landed = mark_landed(live.commit, source.contains)
    return Followed(build=built, landed=landed, refused=tuple(refused))


def mark_landed(commit: str, contains: Callable[[str, str], bool]) -> int:
    """Every merged landing whose merge commit `commit` contains: its held drafts become landed,
    and it lets them go (M4F.3). Safe to repeat, and to run twice at once: the landing is locked
    before its live entries are read, so a second caller finds them let go."""
    count = 0
    held = Landing.objects.filter(state=Landing.State.MERGED, batch_entries__live=True).exclude(
        merge_commit=""
    )
    now = _github.repository()
    for made in held.distinct().order_by("id"):
        if made.repository and not _github.reaches(made.repository, now):
            continue  # merged in another repository, whose commits are not in this one
        try:
            if not contains(made.merge_commit, commit):
                continue
        except GitHubError as error:
            # One landing GitHub cannot check never stops the others; the next round asks again.
            log.warning("landing %s: cannot check its merge: %s", made.public_id, error)
            continue
        with transaction.atomic():
            made = Landing.objects.select_for_update().get(pk=made.pk)
            entries = list(made.batch_entries.filter(live=True).select_related("draft"))
            revisions = {entry.draft_id: entry.revision for entry in entries}
            with drafts.moving_all([entry.draft for entry in entries], "landed") as moves:
                for move in moves:
                    move.done(
                        by=None,
                        revision=revisions[move.draft.pk],
                        reason=f"in the index at {commit[:12]}",
                    )
                    count += 1
            made.batch_entries.filter(live=True).update(live=False)
    return count


@shared_task(name="code_api.landing._follow.follow_main")
def follow_main() -> None:
    source = configured_source()
    if source is not None:
        follow(source)
