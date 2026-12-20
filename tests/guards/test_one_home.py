"""Every closed list of words is written out once."""

from pathlib import Path

from places import REPO

from code_schema import Level
from code_schema.vocabulary import (
    ANSWER_KINDS,
    BLOCK_KINDS,
    CALLOUT_KINDS,
    LINK_KINDS,
    RESOURCE_KINDS,
)
from guards.one_home import copies

LISTS = {
    "ANSWER_KINDS": frozenset(ANSWER_KINDS),
    "BLOCK_KINDS": frozenset(BLOCK_KINDS),
    "CALLOUT_KINDS": frozenset(CALLOUT_KINDS),
    "Level": frozenset(level.value for level in Level),
    "LINK_KINDS": frozenset(LINK_KINDS),
    "RESOURCE_KINDS": frozenset(RESOURCE_KINDS),
    "Role": frozenset({"author", "reviewer", "operator"}),
    "DraftState": frozenset({"open", "submitted", "approved", "landed", "discarded"}),
}
HOMES = {
    "packages/code-schema/src/code_schema/vocabulary.py",
    "apps/web/src/api/schema.ts",  # generated
    "apps/web/src/api/vocabulary.ts",  # generated
}
# Copies a later part removes, with the part. Only ever shorter.
UNTIL = {
    "apps/api/src/code_api/studio/edit_inputs.py": "5: one block class",
    "apps/api/src/code_api/studio/keys.py": "5: a block says whether it is body text",
    "apps/api/src/code_api/studio/ai_edits.py": "5: a block says whether it can be drafted",
    "apps/web/src/studio/workbench/BlockList.tsx": "5: the same, in the web",
    "apps/web/src/studio/workbench/ExamEditor.tsx": "5: a block says whether a stem may hold it",
    "packages/code-problems/src/code_problems/questions/kit.py": "4: the kits sit below the lists",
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
    again = [
        str(copy)
        for copy in found
        if copy.path.relative_to(REPO).as_posix() not in HOMES | UNTIL.keys()
    ]
    assert again == [], "import the list, or take it from api/vocabulary"
    held = {copy.path.relative_to(REPO).as_posix() for copy in found}
    assert UNTIL.keys() <= held, "a copy is gone: take its line out of UNTIL"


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
