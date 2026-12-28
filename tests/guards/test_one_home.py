"""Every closed list of words is written out once."""

from pathlib import Path

from django.apps import apps
from django.db import models
from places import REPO

from code_schema import Answer, Block, Level
from code_schema.vocabulary import (
    CALLOUT_KINDS,
    LINK_KINDS,
    RESOURCE_KINDS,
)
from guards.one_home import copies

LISTS = {
    "Answer.KINDS": frozenset(Answer.KINDS),
    "Block.KINDS": frozenset(Block.KINDS),
    "CALLOUT_KINDS": frozenset(CALLOUT_KINDS),
    "Level": frozenset(level.value for level in Level),
    "LINK_KINDS": frozenset(LINK_KINDS),
    "RESOURCE_KINDS": frozenset(RESOURCE_KINDS),
}


def _choices() -> dict[str, frozenset[str]]:
    """Every list of choices the API's models hold, by its class's name (states and writers spec,
    S5): a new one is guarded without being written out here."""
    apps.get_models()  # every app's models, so every choice, is loaded
    found: dict[str, frozenset[str]] = {}
    pending = list(models.TextChoices.__subclasses__())
    while pending:
        kind = pending.pop()
        pending += kind.__subclasses__()
        if kind.__module__.startswith("code_api."):
            found[kind.__qualname__] = frozenset(str(choice.value) for choice in kind)
    return found


CHOICES = _choices()
LISTS |= CHOICES
HOMES = {
    "packages/code-schema/src/code_schema/vocabulary.py",
    "apps/web/src/api/schema.ts",  # generated
    "apps/web/src/api/vocabulary.ts",  # generated
}


def _files() -> list[Path]:
    python = [*(REPO / "packages").glob("*/src/**/*.py"), *(REPO / "apps/api/src").rglob("*.py")]
    web = [
        path
        for path in (REPO / "apps/web/src").rglob("*.ts*")
        if not path.name.endswith((".test.ts", ".test.tsx", ".fixture.ts"))
    ]
    return [path for path in (*python, *web) if "migrations" not in path.parts]


def test_no_list_is_written_twice() -> None:
    found = [copy for path in _files() for copy in copies(path, LISTS)]
    again = [str(copy) for copy in found if copy.path.relative_to(REPO).as_posix() not in HOMES]
    assert again == [], "import the list, or take it from api/vocabulary"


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


def test_the_lists_include_every_choice() -> None:
    assert {"Role", "DraftState", "RequestState", "TextState", "Job.State"} <= set(CHOICES)
