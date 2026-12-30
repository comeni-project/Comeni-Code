"""names.yaml, at the content root: the nodes that were renamed or removed (self-hosting part 3).

A node's id is the first name its folder ever had, and never changes: links, and everything stored
about a node, use it. Most nodes are not listed, and their folder's name is their id.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from code_schema.fields import shown, slug
from code_schema.problems import Problem
from code_schema.yaml_lines import Lines, load_mapping

REGISTRY = "names.yaml"

_name = slug(noun="node name")


@dataclass(frozen=True)
class Names:
    """`renamed`: each id's later names, oldest first. `removed`: ids of nodes no longer there."""

    renamed: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    removed: tuple[str, ...] = ()

    @cached_property
    def owners(self) -> dict[str, str]:
        """Every listed name, first names included, with the id of the node it belongs to."""
        found = {node_id: node_id for node_id in self.removed}
        for node_id, later in self.renamed.items():
            found |= dict.fromkeys((node_id, *later), node_id)
        return found

    def id_of(self, name: str) -> str:
        return self.owners.get(name, name)

    def current(self, node_id: str) -> str:
        """What a node's folder is called now."""
        return self.renamed.get(node_id, (node_id,))[-1]


class _Unreadable(Exception):
    def __init__(self, message: str, *, at: str | None = None, code: str = "CS0613") -> None:
        super().__init__(message)
        self.message, self.at, self.code = message, at, code


def _slug(value: object, at: str) -> str:
    wrong = _name(value)
    if wrong is not None:
        raise _Unreadable(wrong.message, at=at)
    return str(value)


def _renamed(listed: object) -> dict[str, tuple[str, ...]]:
    if not isinstance(listed, dict):
        raise _Unreadable("must map each id to its later names", at="renamed")
    found: dict[str, tuple[str, ...]] = {}
    for key, later in listed.items():
        node_id = _slug(key, "renamed")
        if not isinstance(later, list) or not later:
            raise _Unreadable("must be a list of the node's later names", at=node_id)
        names = tuple(_slug(name, node_id) for name in later)
        for before, name in zip((node_id, *names), names, strict=False):
            if before == name:
                raise _Unreadable(f"{shown(name)} follows itself, which is no rename", at=node_id)
        found[node_id] = names
    return found


def _removed(listed: object) -> tuple[str, ...]:
    if not isinstance(listed, list):
        raise _Unreadable("must be a list of ids", at="removed")
    found = tuple(_slug(node_id, "removed") for node_id in listed)
    for node_id in found:
        if found.count(node_id) > 1:
            raise _Unreadable(f"{shown(node_id)} is listed twice", at="removed")
    return found


def _one_owner_each(names: Names) -> None:
    owners: dict[str, str] = {}
    listed: dict[str, tuple[str, ...]] = {node_id: (node_id,) for node_id in names.removed}
    listed |= {node_id: (node_id, *later) for node_id, later in names.renamed.items()}
    for node_id, own in listed.items():
        for name in own:
            if (other := owners.setdefault(name, node_id)) != node_id:
                raise _Unreadable(
                    f"{name} is a name of both {other} and {node_id}", at=node_id, code="CS0614"
                )


def parse_names(text: str, *, file: str = REGISTRY) -> tuple[Names, list[Problem]]:
    """The names, or none of them and the first thing wrong: half a list would make a renamed
    node look new, and every link to it broken."""
    data, lines, problems = load_mapping(text, file=file)
    if data is None:
        return Names(), problems
    try:
        for key in data:
            if key not in ("renamed", "removed"):
                raise _Unreadable("is not read; the file holds `renamed` and `removed`", at=key)
        names = Names(
            renamed=_renamed(data["renamed"]) if "renamed" in data else {},
            removed=_removed(data["removed"]) if "removed" in data else (),
        )
        _one_owner_each(names)
    except _Unreadable as wrong:
        line = line_of(data, lines, wrong.at)
        said = Problem(file=file, field=wrong.at, line=line, code=wrong.code, message=wrong.message)
        return Names(), [said]
    return names, []


def line_of(data: dict[str, object], lines: Lines, at: str | None) -> int | None:
    """A top key's line, or that of an id under `renamed`."""
    if at is None or at in data:
        return None if at is None else lines.get(at)
    renamed = data.get("renamed")
    return lines.of(renamed, at) if isinstance(renamed, dict) else None


def read_names(root: Path) -> tuple[Names, list[Problem]]:
    """No file is no rename."""
    path = root / REGISTRY
    if not path.is_file():
        return Names(), []
    try:
        return parse_names(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return Names(), [Problem(file=REGISTRY, code="CS0022", message="the file is not UTF-8")]


def line_in(root: Path, node_id: str) -> int | None:
    """Where names.yaml lists `node_id` under `renamed`."""
    data, lines, _ = load_mapping((root / REGISTRY).read_text(encoding="utf-8"), file=REGISTRY)
    return None if data is None else line_of(data, lines, node_id)
