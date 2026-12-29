"""A proposal kind is its class (AI kinds spec, A1): no module of `assist/` but the kinds' own asks
a proposal's kind by its word."""

import ast
from pathlib import Path

from places import REPO

ASSIST = REPO / "apps/api/src/code_api/assist"
HOME = "_kinds.py"
WORDS = {"block", "resource", "figure"}


def _kind(node: ast.expr) -> bool:
    return (isinstance(node, ast.Attribute) and node.attr == "kind") or (
        isinstance(node, ast.Name) and node.id == "kind"
    )


def _said(node: ast.AST, words: set[str]) -> bool:
    """A kind's word, or a tuple, list or set of them."""
    if isinstance(node, ast.Constant):
        return node.value in words
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        return any(_said(each, words) for each in node.elts)
    return False


def asked(source: str) -> list[int]:
    """Each line comparing a kind with a proposal kind's word (`==`, `in`, a `case`), keying a table
    by a kind, or naming one as `kind=`."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            if any(_said(s, WORDS) for s in sides) and any(_kind(s) for s in sides):
                found.append(node.lineno)
        elif isinstance(node, ast.Match) and _kind(node.subject):
            found += [case.pattern.lineno for case in node.cases if _pattern(case.pattern)]
        elif (
            isinstance(node, ast.Subscript)
            and _kind(node.slice)
            and not (isinstance(node.value, ast.Attribute) and node.value.attr == "KINDS")
        ):
            # SITES[proposal.kind]: a table beside the classes (a registry's own KINDS is not).
            found.append(node.lineno)
        elif (
            isinstance(node, ast.keyword)
            and node.arg == "kind"
            and isinstance(node.value, ast.Constant)
            and node.value.value in WORDS
        ):
            found.append(node.value.lineno)
    return sorted(found)


def _pattern(pattern: ast.pattern) -> bool:
    if isinstance(pattern, ast.MatchValue):
        return _said(pattern.value, WORDS)
    return isinstance(pattern, ast.MatchOr) and any(_pattern(p) for p in pattern.patterns)


def test_no_module_but_the_kinds_asks_a_proposals_kind() -> None:
    left = [
        f"{path.name}:{line}"
        for path in sorted(ASSIST.rglob("*.py"))
        if path.name != HOME
        for line in asked(path.read_text(encoding="utf-8"))
    ]
    assert left == [], "ask the proposal's kind class (ProposalKind.of)"


def test_the_guard_sees_a_kind_asked(tmp_path: Path) -> None:
    planted = (
        'if proposal.kind == "resource":\n    pass\n'
        "site = SITES[proposal.kind]\n"
        'ask = Ask(kind="block")\n'
        'if block.kind == "text":\n    pass\n'
        'if proposal.kind in ("resource", "figure"):\n    pass\n'
        'match proposal.kind:\n    case "figure":\n        pass\n'
        "site = self.SITES[held.kind]\n"
    )
    assert asked(planted) == [1, 3, 4, 7, 10, 12]


AI = REPO / "apps/api/src/code_api/ai"
CONNECTION_WORDS = {"chatgpt", "self-hosted", "hosted"}


def compared(source: str, words: set[str]) -> list[int]:
    """Each line comparing a kind with one of `words` (a lookup's `kind=` is not a comparison)."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            if any(_said(s, words) for s in sides) and any(_kind(s) for s in sides):
                found.append(node.lineno)
    return found


def test_no_module_but_the_connections_asks_a_connections_kind() -> None:
    left = [
        f"{path.name}:{line}"
        for path in sorted(AI.rglob("*.py"))
        if path.name != "connections.py"
        for line in compared(path.read_text(encoding="utf-8"), CONNECTION_WORDS)
    ]
    assert left == [], "ask the connection's kind class (ConnectionKind.of)"
    assert compared('if row.kind == "hosted":\n    pass\n', CONNECTION_WORDS) == [1]
