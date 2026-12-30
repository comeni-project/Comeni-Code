"""The packages a site keeps (self-hosting part 4, P6–P7): the only code that writes them. A kept
package arrived whole; whether its content is good is the build's to say."""

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from django.db import transaction
from django.db.models import QuerySet

from code_api.content.models import ContentPackage, IndexBuild
from code_schema import Problem
from code_schema.packages import Package, read_package

PACKAGE = "package"  # the source a build of one records


@dataclass(frozen=True)
class Kept:
    package: Package | None  # what the file is; None with its problem when it is not a package
    problems: list[Problem]
    newest: int | None  # the newest version kept, now


def packages() -> QuerySet[ContentPackage]:
    """The kept ones, newest first, without their bytes."""
    return ContentPackage.objects.defer("data").order_by("-version")


def _in_use() -> int | None:
    """The version last shown, whatever format it was built in."""
    built = IndexBuild.objects.filter(outcome=IndexBuild.Outcome.APPLIED, source=PACKAGE)
    return built.order_by("-id").values_list("version", flat=True).first()


def keep(data: bytes, *, address: str = "", etag: str = "") -> Kept:
    """Keep a package newer than every other, and beside it only the one in use: a refused one is
    kept too, since newer code may read it. `etag` is what `address` called these very bytes."""
    with tempfile.TemporaryDirectory(prefix="code-package-") as folder:
        package, problems = read_package(data, Path(folder))
    newest = ContentPackage.objects.order_by("-version").first()
    if package is None:
        return Kept(None, problems, None if newest is None else newest.version)
    if newest is not None and package.version <= newest.version:
        if bytes(newest.data) == data and address:
            newest.address, newest.etag = address, etag
            newest.save(update_fields=["address", "etag"])
        return Kept(package, [], newest.version)
    with transaction.atomic():
        ContentPackage.objects.create(
            version=package.version, commit=package.commit, data=data, address=address, etag=etag
        )
        used = _in_use() or (None if newest is None else newest.version)
        ContentPackage.objects.exclude(version__in=[package.version, used or 0]).delete()
    return Kept(package, [], package.version)


@contextmanager
def opened(version: int) -> Iterator[Path]:
    """A kept package's content in a folder, deleted afterwards."""
    data = bytes(ContentPackage.objects.get(version=version).data)
    with tempfile.TemporaryDirectory(prefix="code-package-") as folder:
        read_package(data, Path(folder))
        yield Path(folder)
