"""Every closed list of words is written out once."""

import importlib
import pkgutil
from collections.abc import Iterator
from enum import Enum, EnumType, StrEnum
from pathlib import Path

from django.db import models
from places import REPO

import code_api
from code_api.assist.services import ProposalKind
from code_api.vocabulary import LISTS as VOCABULARY
from code_schema import Answer, Block, Level
from code_schema.node import CORE_FIELDS
from code_schema.vocabulary import (
    CALLOUT_KINDS,
    LINK_KINDS,
    RESOURCE_KINDS,
)
from guards.one_home import Copy, copies

LISTS = {
    "Answer.KINDS": frozenset(Answer.KINDS),
    "Block.KINDS": frozenset(Block.KINDS),
    "ProposalKind.KINDS": frozenset(ProposalKind.KINDS),
    "CALLOUT_KINDS": frozenset(CALLOUT_KINDS),
    "Level": frozenset(level.value for level in Level),
    "LINK_KINDS": frozenset(LINK_KINDS),
    "RESOURCE_KINDS": frozenset(RESOURCE_KINDS),
    # A node's own fields, derived from `NodeFields` (second audit, part 8, R1).
    "CORE_FIELDS": frozenset(CORE_FIELDS),
}


def _loaded() -> None:
    """Every module of the API, so every list of choices is defined whichever tests ran first."""
    for module in pkgutil.walk_packages(code_api.__path__, "code_api."):
        if ".migrations" not in module.name and not module.name.endswith(".celery"):
            importlib.import_module(module.name)


def _subclasses(base: type) -> Iterator[type]:
    for kind in base.__subclasses__():
        yield kind
        yield from _subclasses(kind)


def _choices() -> dict[str, frozenset[str]]:
    """Every closed list the API holds as a class (its models' `TextChoices`, and `StrEnum`s such
    as an account's state), by the class's name (states and writers spec, S5): a new one is guarded
    without being written out here."""
    _loaded()
    found: dict[str, frozenset[str]] = {}
    for kind in {*_subclasses(models.TextChoices), *_subclasses(StrEnum)}:
        if kind.__module__.startswith("code_api.") and isinstance(kind, EnumType):
            name = kind.__qualname__
            assert name not in found and name not in LISTS, f"two lists are called {name}"
            members: list[Enum] = list(kind)
            found[name] = frozenset(str(choice.value) for choice in members)
    return found


CHOICES = _choices()
LISTS |= CHOICES
# Every list the API sends the web (`x-vocabulary`), by its name there (part 7, G1).
SENT = {
    name: frozenset(words)
    for name, (_, words) in VOCABULARY.items()
    if name not in {"LICENCES"}  # words of the world (licence names), not a closed list of ours
}
# Each only once: one already guarded by its own name (LEVELS is Level) is not named twice.
LISTS |= {
    f"vocabulary.{name}": words for name, words in SENT.items() if words not in LISTS.values()
}
# Where a list may be written out, and which (None: any, as in a list's home or a generated file).
HOMES: dict[str, frozenset[str] | None] = {
    "packages/code-schema/src/code_schema/vocabulary.py": None,
    "apps/web/src/api/schema.ts": None,  # generated
    "apps/web/src/api/vocabulary.ts": None,  # generated
    # The kinds' names as a Literal for the API's schemas, held to the classes by a test.
    "apps/api/src/code_api/assist/_kinds.py": frozenset({"ProposalKind.KINDS"}),
    # A request's stages, the Literal the API's schemas take (STAGES and SETTLED with it).
    "apps/api/src/code_api/requests/_implementing.py": frozenset({"vocabulary.STAGES"}),
}


def _files() -> list[Path]:
    python = [*(REPO / "packages").glob("*/src/**/*.py"), *(REPO / "apps/api/src").rglob("*.py")]
    web = [
        path
        for path in (REPO / "apps/web/src").rglob("*.ts*")
        if not path.name.endswith((".test.ts", ".test.tsx", ".fixture.ts"))
    ]
    return [path for path in (*python, *web) if "migrations" not in path.parts]


def again(found: list[Copy]) -> list[str]:
    """The copies outside their homes: a home holds its own lists; a generated file, any."""
    return [
        str(copy)
        for copy in found
        if (home := copy.path.relative_to(REPO).as_posix()) not in HOMES
        or ((own := HOMES[home]) is not None and copy.words not in own)
    ]


def test_no_list_is_written_twice() -> None:
    found = [copy for path in _files() for copy in copies(path, LISTS)]
    assert again(found) == [], "import the list, or take it from api/vocabulary"


def test_the_guard_finds_a_planted_copy(tmp_path: Path) -> None:
    python = tmp_path / "a.py"
    python.write_text(
        'LEVELS = ["first-steps", "advanced", "foundations"]\n'
        'Kind = Literal["misconception", "caveat", "convention"]\n'
        'FINE = ("first-steps", "advanced", "another word")\n'
    )
    web = tmp_path / "b.ts"
    web.write_text(
        'const A = [\n  "video",\n  "reading",\n  "tutorial",\n];\n'
        'type B = "needs" | "goes-deeper" | "related";\n'
        'const C = ["video", "reading", "podcast"];\n'
    )
    found = [(copy.line, copy.words) for path in (python, web) for copy in copies(path, LISTS)]
    assert found == [
        (1, "Level"),
        (2, "CALLOUT_KINDS"),
        (1, "RESOURCE_KINDS"),
        (6, "LINK_KINDS"),
    ]


def test_the_guard_finds_a_copy_of_a_list_the_web_is_sent(tmp_path: Path) -> None:
    """Planted (part 7's review): a list only `x-vocabulary` names is guarded too."""
    name, words = next(
        (name, words) for name, words in LISTS.items() if name.startswith("vocabulary.")
    )
    planted = tmp_path / "a.py"
    planted.write_text(f"WORDS = {sorted(words)!r}\n")
    assert [copy.words for copy in copies(planted, LISTS)] == [name]


def test_a_home_holds_only_its_own_list() -> None:
    """A file allowed one list's copy is not allowed another's (part 7's review)."""
    implementing = REPO / "apps/api/src/code_api/requests/_implementing.py"
    assert not again([Copy(implementing, 1, "vocabulary.STAGES")])
    assert again([Copy(implementing, 1, "Level")]) == [f"{implementing}:1: writes out Level again"]


def test_the_guard_finds_a_node_s_fields_written_out(tmp_path: Path) -> None:
    """Planted (part 8): a list of a node's own fields is a second list of them."""
    planted = tmp_path / "a.py"
    planted.write_text('NAMES = ("title", "claim", "minutes")\n')
    assert [copy.words for copy in copies(planted, LISTS)] == ["CORE_FIELDS"]


def test_the_lists_include_every_choice() -> None:
    expected = {"Role", "DraftState", "RequestState", "TextState", "Job.State", "Judging"}
    assert expected <= set(CHOICES)
