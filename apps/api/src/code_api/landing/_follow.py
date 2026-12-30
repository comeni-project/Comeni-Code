"""The index follows the content repository's main (M4.7 spec, M4F.1–M4F.2).

One method, `follow(source)`, a reconciler: what should be (the source's head) against what is
(the live build's commit); build if they differ; then mark landed. Only where content comes from
varies: `GitHubSource` reads main through the app, `FolderSource` a local folder, and
`configured_source()` picks one from the settings. Each round is safe to repeat.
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
from code_api.landing import _github
from code_api.landing._github import GitHub, GitHubError
from code_api.landing.models import Landing

log = logging.getLogger(__name__)
FOLLOW_LOCK = 5_172_032
MAIN_KEY = "studio:follow:main"


class Source(Protocol):
    @property
    def kind(self) -> str:
        """Recorded on each build: "github" (main) or "folder"."""
        ...

    def head(self) -> str | None: ...
    def checkout(self, head: str | None) -> AbstractContextManager[Path]: ...
    def contains(self, ancestor: str, commit: str) -> bool: ...


@dataclass(frozen=True)
class FolderSource:
    """A local folder (a development stack, the tests). Its head is unknown unless given, so every
    round reads it, and builds when it changed (#614); nothing lands from it."""

    path: Path
    commit: str = ""
    kind: ClassVar[str] = "folder"

    def head(self) -> str | None:
        return self.commit or None

    @contextmanager
    def checkout(self, head: str | None) -> Iterator[Path]:
        yield self.path

    def contains(self, ancestor: str, commit: str) -> bool:
        return False


@dataclass(frozen=True)
class GitHubSource:
    """main on GitHub, through the app's client: a commit's tarball, unpacked to a temporary
    folder deleted afterwards."""

    client: GitHub
    kind: ClassVar[str] = "github"

    def head(self) -> str | None:
        return self.client.head()

    @contextmanager
    def checkout(self, head: str | None) -> Iterator[Path]:
        assert head is not None
        with tempfile.TemporaryDirectory(prefix="code-follow-") as folder:
            yield self.client.tarball(head, Path(folder))

    def contains(self, ancestor: str, commit: str) -> bool:
        return self.client.contains(ancestor, commit)


def configured_source() -> Source | None:
    """The GitHub App when it is configured (M4.6), else CODE_CONTENT_ROOT, else none."""
    client = _github.from_settings()
    if client is not None:
        return GitHubSource(client)
    root: Path | None = settings.CODE_CONTENT_ROOT
    return None if root is None else FolderSource(root)


@dataclass(frozen=True)
class Followed:
    build: IndexBuild | None  # the build this round made; None when nothing was built
    landed: int
    skipped: bool = False  # another follower held the lock


def _live() -> IndexBuild | None:
    return content.applied()


def _last_good() -> str | None:
    """The commit of main's latest applied build: from the GitHub source only, never a folder
    build that was given a commit (the final review)."""
    build = content.applied_from(GitHubSource.kind)
    return None if build is None else build.commit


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
    want = source.head()
    if want is not None and source.kind == GitHubSource.kind:
        cache.set(MAIN_KEY, {"head": want, "checked_at": timezone.now().isoformat()}, None)
    live = _live()
    built: IndexBuild | None = None
    stale = want is None or live is None or live.commit != want or live.source != source.kind
    if stale and source.kind == GitHubSource.kind and want is not None and content.refused(want):
        # main's head was refused: keep main's last good build live, never another folder's — and
        # not one refused since (a stricter validator), which would be fetched every round.
        want = _last_good()
        stale = (
            want is not None
            and not content.refused(want)
            and (live is None or live.commit != want or live.source != source.kind)
        )
    if stale:
        with source.checkout(want) as folder:
            build = rebuild_index if again else refresh_index
            built = build(folder, commit=want or "", source=source.kind)
    live = _live()
    landed = 0
    if live is not None and live.commit and live.source == source.kind:
        landed = mark_landed(live.commit, source.contains)
    return Followed(build=built, landed=landed)


def mark_landed(commit: str, contains: Callable[[str, str], bool]) -> int:
    """Every merged landing whose merge commit `commit` contains: its held drafts become landed,
    and it lets them go (M4F.3). Safe to repeat, and to run twice at once: the landing is locked
    before its live entries are read, so a second caller finds them let go."""
    count = 0
    held = Landing.objects.filter(state=Landing.State.MERGED, batch_entries__live=True).exclude(
        merge_commit=""
    )
    for made in held.distinct().order_by("id"):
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
