"""One way to refuse (one-representation spec, part 4): a refusal is raised as a `DomainError`,
whose class holds its code, its status and its sentence, and one handler answers with it. A route
that builds an error answer by hand fails here."""

import ast
from pathlib import Path

from places import REPO

API = REPO / "apps" / "api" / "src" / "code_api"
# 503 with a report is health's answer, not a refusal (M0 part 3).
ANSWERS = {"health/api.py"}


# Django's own refusals answer with no code and no sentence of ours (part 7, G1).
CODELESS = {"get_object_or_404", "get_list_or_404", "Http404"}


def by_hand(source: str) -> list[int]:
    """Each line that builds an error answer: `Status(404, …)`, a `Message(…)`, or one of Django's
    codeless refusals (`get_object_or_404`, `Http404`), however it is named."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name | ast.Attribute):
            name = node.id if isinstance(node, ast.Name) else node.attr
            if name in CODELESS:
                found.append(node.lineno)
            continue
        if isinstance(node, ast.ImportFrom):
            found += [node.lineno for alias in node.names if alias.name in CODELESS]
            continue
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        first = node.args[0] if node.args else None
        status = first.value if isinstance(first, ast.Constant) else None
        errs = node.func.id == "Status" and isinstance(status, int) and status >= 400
        if errs or node.func.id == "Message":
            found.append(node.lineno)
    return sorted(found)


def modules() -> list[Path]:
    return [p for p in sorted(API.rglob("*.py")) if "migrations" not in p.parts]


def test_the_guard_sees_an_answer_built_by_hand() -> None:
    planted = 'def r():\n    return Status(404, Message(detail="No.", code="CA0201"))\n'
    assert by_hand(planted) == [2, 2]
    assert by_hand("def r():\n    return Status(201, made)\n") == []
    codeless = "from django.shortcuts import get_object_or_404\nrow = get_object_or_404(C, pk=1)\n"
    assert sorted(set(by_hand(codeless))) == [1, 2]
    assert by_hand("raise django.http.Http404\n") == [1]


def test_no_route_builds_an_error_answer() -> None:
    left = {
        str(path.relative_to(API)): lines
        for path in modules()
        if str(path.relative_to(API)) not in ANSWERS | {"errors.py"}
        and (lines := by_hand(path.read_text(encoding="utf-8")))
    }
    assert left == {}


# Codes two classes share on purpose, each with why.
SHARED = {
    # A discarded draft is gone for every step (M4.4): it says so, under no draft's code.
    frozenset({"NoSuchDraft", "Discarded"}),
}


def _base(node: ast.expr) -> str | None:
    """A base's own name, written bare or through a module (`errors.DomainError`)."""
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else None


def codes_set(source: str) -> list[tuple[str, str, tuple[str, ...]]]:
    """Each class that sets its own code: (class, code, its bases' names). Classes only: a code
    a job or a call passes as a literal is not a refusal's, and is not held here."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.ClassDef):
            continue
        bases = tuple(said for base in node.bases if (said := _base(base)) is not None)
        for statement in node.body:
            if isinstance(statement, ast.AnnAssign):
                given = statement.value
                if (
                    isinstance(statement.target, ast.Name)
                    and statement.target.id == "code"
                    and isinstance(given, ast.Constant)
                    and isinstance(given.value, str)
                ):
                    found.append((node.name, given.value, bases))
                continue
            if not isinstance(statement, ast.Assign):
                continue
            for target in statement.targets:
                names = target.elts if isinstance(target, ast.Tuple) else [target]
                values = (
                    statement.value.elts
                    if isinstance(statement.value, ast.Tuple)
                    else [statement.value]
                )
                for name, value in zip(names, values, strict=False):
                    if (
                        isinstance(name, ast.Name)
                        and name.id == "code"
                        and isinstance(value, ast.Constant)
                        and isinstance(value.value, str)
                    ):
                        found.append((node.name, value.value, bases))
    return found


def shared_codes(sources: list[str]) -> list[str]:
    """Codes set by two classes, neither descending from the other, and not named in SHARED."""
    by_code: dict[str, list[tuple[str, tuple[str, ...]]]] = {}
    parents: dict[str, set[str]] = {}
    for source in sources:
        for name, code, bases in codes_set(source):
            by_code.setdefault(code, []).append((name, bases))
            parents.setdefault(name, set()).update(bases)

    def descends(child: str, parent: str) -> bool:
        waiting: list[str] = [child]
        met: set[str] = set()
        while waiting:
            for base in parents.get(waiting.pop(), set()) - met:
                if base == parent:
                    return True
                met.add(base)
                waiting.append(base)
        return False

    found = []
    for code, holders in sorted(by_code.items()):
        for at, (one, _) in enumerate(holders):
            for other, _ in holders[at + 1 :]:
                related = descends(one, other) or descends(other, one)
                if not related and frozenset({one, other}) not in SHARED:
                    found.append(f"{code}: {one} and {other}")
    return found


def test_the_guard_sees_a_code_two_classes_share() -> None:
    planted = (
        'class A(DomainError):\n    code, status = "CA0999", 404\n'
        'class B(errors.DomainError):\n    code: str = "CA0999"\n'
        'class C(A):\n    code = "CA0999"\n'
        'class D(C):\n    code = "CA0999"\n'
    )
    assert shared_codes([planted]) == ["CA0999: A and B", "CA0999: B and C", "CA0999: B and D"]


def test_each_code_is_one_refusal() -> None:
    """N4: one class per code, with its sentence (the second audit found five sharing CA0201)."""
    assert shared_codes([path.read_text(encoding="utf-8") for path in modules()]) == []
