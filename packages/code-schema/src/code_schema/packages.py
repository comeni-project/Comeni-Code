"""A content package: the published content as one file (self-hosting part 4, P1).

`write_package` and `read_package` are the only code that knows its shape: a `tar.gz` of the
registries, every node's folder, the licence and package.yaml, which says its version and the
commit it was made from. The bytes come and go as bytes: who sends them is not known here.
"""

from __future__ import annotations

import gzip
import io
import re
import tarfile
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from code_schema.content import read_content
from code_schema.names import REGISTRY as NAMES
from code_schema.problems import Problem
from code_schema.providers import REGISTRY as PROVIDERS
from code_schema.regions import REGISTRY as REGIONS
from code_schema.yaml_lines import load_mapping

MANIFEST = "package.yaml"
# Beside the nodes: what is read, and the licence whoever has the file must have too.
_TOP = (REGIONS, PROVIDERS, NAMES, "LICENSE")
MAX_UNPACKED = 500 * 1024 * 1024
MAX_VERSION = 2**31 - 1  # what a database's integer holds
_MAX_MANIFEST = 1000  # bytes

_COMMIT = re.compile(r"[0-9a-f]{40}")
_CHUNK = 1 << 16


@dataclass(frozen=True)
class Package:
    version: int
    commit: str


class BadArchive(ValueError):
    """The bytes are not an archive this may unpack; the message says why."""


def _text(package: Package) -> bytes:
    # In quotes: a commit of digits alone would read back as a number.
    return f'version: {package.version}\ncommit: "{package.commit}"\n'.encode()


def write_package(root: Path, package: Package) -> bytes:
    """`root`'s content as a package. Its order, times and owners are fixed, so the same content
    makes the same bytes. The caller has validated it. A link is refused: what it points at could
    be anything on this machine, and a package is public."""
    real = root.resolve()
    files = [root / name for name in _TOP]
    for folder in read_content(root).folders.values():
        files += (root / folder).rglob("*")
    for path in files:
        if path.exists() and path.resolve() != real / path.relative_to(root):
            raise ValueError(f"{path.relative_to(root).as_posix()} is a link")
    held = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in files
        if path.is_file() and not any(part.startswith(".") for part in path.relative_to(root).parts)
    }
    held[MANIFEST] = _text(package)
    out = io.BytesIO()
    with (
        gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0) as packed,
        tarfile.open(fileobj=packed, mode="w", format=tarfile.PAX_FORMAT) as tar,
    ):
        for name in sorted(held):
            info = tarfile.TarInfo(name)
            info.size = len(held[name])
            tar.addfile(info, io.BytesIO(held[name]))
    return out.getvalue()


def _whole(archive: IO[bytes], out: IO[bytes], limit: int) -> None:
    """The archive decompressed to its last byte, which is what checks its sum."""
    size = 0
    with gzip.GzipFile(fileobj=archive) as packed:
        while chunk := packed.read(_CHUNK):
            size += len(chunk)
            if size > limit:
                raise BadArchive(f"it unpacks to more than {limit // 1_000_000} MB")
            out.write(chunk)
    out.seek(0)


def unpack(archive: IO[bytes], into: Path, *, limit: int = MAX_UNPACKED) -> None:
    """A `tar.gz` unpacked in `into`, or `BadArchive` and nothing written: one that is damaged,
    too large, or has a path outside its folder. A disk that fails is raised as it is: it says
    nothing about the archive."""
    with tempfile.TemporaryFile() as whole:
        try:
            _whole(archive, whole, limit)
            with tarfile.open(fileobj=whole, mode="r:") as tar:
                size = 0
                for member in tar.getmembers():
                    # A sparse file says it is larger than what the archive holds of it.
                    size += member.size
                    if member.issparse() or size > limit:
                        raise BadArchive(f"{member.name} is larger than it says")
                    # The `data` filter strips a leading / quietly; refuse it, and `..`.
                    if member.name.startswith("/") or ".." in Path(member.name).parts:
                        raise BadArchive(f"it has a path outside its folder: {member.name}")
                    tarfile.data_filter(member, str(into))
                tar.extractall(into, filter="data")
        except (
            tarfile.TarError,
            gzip.BadGzipFile,
            EOFError,
            zlib.error,
            OverflowError,
        ) as error:
            raise BadArchive(f"it could not be unpacked: {error}") from error


def _manifest(into: Path) -> Package:
    path = into / MANIFEST
    if not path.is_file():
        raise BadArchive(f"it has no {MANIFEST}")
    if path.stat().st_size > _MAX_MANIFEST:
        raise BadArchive(f"its {MANIFEST} is too long")
    try:
        data, _, problems = load_mapping(path.read_text(encoding="utf-8"), file=MANIFEST)
    except UnicodeDecodeError as error:
        raise BadArchive(f"its {MANIFEST} is not UTF-8") from error
    if data is None:
        raise BadArchive(f"its {MANIFEST} cannot be read: {problems[0].message}")
    version, commit = data.get("version"), data.get("commit")
    if type(version) is not int or not 1 <= version <= MAX_VERSION:
        raise BadArchive(f"its version is not a whole number from 1 to {MAX_VERSION}")
    if not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
        raise BadArchive("its commit is not 40 hexadecimal characters")
    return Package(version=version, commit=commit)


def read_package(
    data: bytes, into: Path, *, limit: int = MAX_UNPACKED
) -> tuple[Package | None, list[Problem]]:
    """The package, its content unpacked in the empty folder `into`; or why it is not one. Whether
    the content is good is `read_content`'s to say."""
    try:
        unpack(io.BytesIO(data), into, limit=limit)
        return _manifest(into), []
    except BadArchive as wrong:
        return None, [Problem(file=MANIFEST, code="CS0711", message=str(wrong))]
