"""One way to refuse (one-representation spec, part 4): a refusal is raised as a `DomainError`,
whose class holds its code, its status and its sentence, and one handler answers with it. A route
that builds an error answer by hand fails here."""

import ast
from pathlib import Path

from places import REPO

API = REPO / "apps" / "api" / "src" / "code_api"
# 503 with a report is health's answer, not a refusal (M0 part 3).
ANSWERS = {"health/api.py"}


def by_hand(source: str) -> list[int]:
    """Each line that builds an error answer: `Status(404, …)`, or a `Message(…)`."""
    found = []
    for node in ast.walk(ast.parse(source)):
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


def test_no_route_builds_an_error_answer() -> None:
    left = {
        str(path.relative_to(API)): lines
        for path in modules()
        if str(path.relative_to(API)) not in ANSWERS | {"errors.py"}
        and (lines := by_hand(path.read_text(encoding="utf-8")))
    }
    assert left == {}
