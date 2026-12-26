"""The index's builds, as other apps ask for them (M4.7 spec, M4F.2): the one a draft started
from, the live one, main's last good one, whether a commit was refused."""

from code_api.content.models import IndexBuild, Region

APPLIED = IndexBuild.Outcome.APPLIED


def applied() -> IndexBuild | None:
    """The latest applied build: what learners read."""
    return IndexBuild.objects.filter(outcome=APPLIED).order_by("-id").first()


def latest() -> IndexBuild | None:
    """The latest attempt, applied or refused."""
    return IndexBuild.objects.order_by("-id").first()


def applied_from(*, digest: str | None = None, source: str | None = None) -> IndexBuild | None:
    """The latest applied build with a commit, of that digest or from that source."""
    found = IndexBuild.objects.filter(outcome=APPLIED).exclude(commit="")
    if digest is not None:
        found = found.filter(digest=digest)
    if source is not None:
        found = found.filter(source=source)
    return found.order_by("-id").first()


def built_from(commit: str) -> IndexBuild | None:
    """The latest build of that commit."""
    return IndexBuild.objects.filter(commit=commit).order_by("-id").first()


def regions() -> list[Region]:
    """The registered regions, in their order."""
    return list(Region.objects.order_by("position"))
