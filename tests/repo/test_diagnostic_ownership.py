"""The registry and the source agree (spec M4D.6).

Each package writes only its own prefix; every declared code is written somewhere, so the registry
collects no dead entries; and every declared code is named by some test, so swapping two codes
fails a test (the second review checkpoint found 18 that none named).
"""

import re
from pathlib import Path

from places import REPO

from code_schema.diagnostics import DIAGNOSTICS

SOURCES = {
    "CS": REPO / "packages" / "code-schema" / "src",
    # code-figures writes its findings' codes, declared in code-schema's registry (M6FG.2).
    "CS ": REPO / "packages" / "code-figures" / "src",
    # code-problems writes its self-test's codes the same way (M6.7 spec, M6PR.5).
    "CS  ": REPO / "packages" / "code-problems" / "src",
    "CW": REPO / "packages" / "code-weaver" / "src",
    "CA": REPO / "apps" / "api" / "src",
}
TESTS = [REPO / "tests", REPO / "apps" / "api" / "tests"]
# A code appears in source as a literal ("CS0201") or at the start of a message ("CA0004 …").
MENTION = re.compile(r"\b(C[SWA]\d{4})\b")


def written(root: Path) -> set[str]:
    return {
        code
        for path in root.rglob("*.py")
        for code in MENTION.findall(path.read_text(encoding="utf-8"))
    }


def live() -> set[str]:
    return {code for code, entry in DIAGNOSTICS.items() if not entry.retired}


def foreign(prefix: str, root: Path) -> list[str]:
    """The codes `root` writes under another package's prefix."""
    return sorted(code for code in written(root) if not code.startswith(prefix.strip()))


def test_each_package_writes_only_its_own_prefix() -> None:
    for prefix, root in SOURCES.items():
        assert foreign(prefix, root) == [], f"{root} writes {foreign(prefix, root)}"


def test_the_check_sees_a_code_written_under_another_prefix(tmp_path: Path) -> None:
    """Planted (part 7, G1): an API code written inside a package."""
    (tmp_path / "a.py").write_text('code = "CA0201"  # and CS0101 is its own\n')
    assert foreign("CS", tmp_path) == ["CA0201"]


def test_every_declared_code_is_written_somewhere() -> None:
    everywhere = set().union(*(written(root) for root in SOURCES.values()))
    assert sorted(live() - everywhere) == []


def test_every_code_written_is_declared() -> None:
    everywhere = set().union(*(written(root) for root in SOURCES.values()))
    assert sorted(everywhere - set(DIAGNOSTICS)) == []


def test_every_declared_code_is_named_by_a_test() -> None:
    named = {
        code
        for root in TESTS
        for path in root.rglob("test_*.py")
        for code in MENTION.findall(path.read_text(encoding="utf-8"))
    }
    assert sorted(live() - named) == []


def test_code_figures_writes_only_the_figures_band() -> None:
    from code_figures import CODES

    assert written(SOURCES["CS "]) == set(CODES)
    assert all(DIAGNOSTICS[code].concern == "figures" for code in CODES)


def test_code_problems_writes_only_its_kits_codes() -> None:
    """A problem kit's in the problems band; a question kit's in the exam's, where its question is
    written (M8.6 spec, V3)."""
    from code_problems import CODES, QUESTION_CODES

    assert written(SOURCES["CS  "]) == set(CODES | QUESTION_CODES)
    assert all(DIAGNOSTICS[code].concern == "problems" for code in CODES)
    assert all(DIAGNOSTICS[code].concern == "exam" for code in QUESTION_CODES)
