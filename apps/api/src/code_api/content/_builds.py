"""The index's builds, as other apps ask for them (M4.7 spec, M4F.2): the one a draft started
from, the live one, main's last good one, whether a commit was refused."""

import hashlib
from functools import cache
from pathlib import Path

import code_problems
from django.db.models import QuerySet

import code_figures
import code_graph
import code_schema
from code_api.codec import shape
from code_api.content.models import IndexBuild, Region
from code_schema import Node

APPLIED = IndexBuild.Outcome.APPLIED
REFUSED = IndexBuild.Outcome.REFUSED
# The shape of the documents a build writes: a build of another shape is not read (#597). Raise the
# number when a build writes something more beside them (2: digests and names).
FORMAT = f"{shape(Node)}.2"


@cache
def reader() -> str:
    """A short digest of the code that reads content. A refusal is this code's word, so newer code
    tries the same commit again (#613); no version number has to be remembered."""
    digest = hashlib.sha256()
    for package in (code_figures, code_graph, code_problems, code_schema):
        root = Path(package.__path__[0])
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                digest.update(path.relative_to(root).as_posix().encode() + b"\0")
                digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def readable() -> QuerySet[IndexBuild]:
    """The applied builds this code can read: of its own format."""
    return IndexBuild.objects.filter(outcome=APPLIED, format=FORMAT)


def applied() -> IndexBuild | None:
    """The latest applied build: what learners read."""
    return readable().order_by("-id").first()


def has_lessons() -> bool:
    """Whether learners have anything to read."""
    build = applied()
    return build is not None and build.node_count > 0


def latest() -> IndexBuild | None:
    """The latest attempt, applied or refused."""
    return IndexBuild.objects.order_by("-id").first()


def applied_from(source: str) -> IndexBuild | None:
    """The latest applied build with a commit from that source. Its commit is
    what is asked for, so a build of an older format counts too (#618)."""
    found = IndexBuild.objects.filter(outcome=APPLIED, source=source).exclude(commit="")
    return found.order_by("-id").first()


def refused(commit: str) -> bool:
    """Whether this code's last word on that commit was no."""
    last = IndexBuild.objects.filter(commit=commit).order_by("-id").first()
    return last is not None and last.outcome == REFUSED and last.reader == reader()


def regions() -> list[Region]:
    """The registered regions, in their order."""
    return list(Region.objects.order_by("position"))
