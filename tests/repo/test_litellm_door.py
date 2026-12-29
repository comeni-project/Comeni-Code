"""Models are reached through one door (M5.1 spec, M5G.1): only `code_api.ai` imports LiteLLM."""

import ast
from pathlib import Path

from places import REPO

DOOR = REPO / "apps" / "api" / "src" / "code_api" / "ai"
# Tests may name LiteLLM: one pins the private methods the ChatGPT sign-in drives (M5G.4).
TESTS = REPO / "apps" / "api" / "tests"
SOURCES = [REPO / "apps", REPO / "packages"]


def imported(node: ast.AST, path: Path) -> list[str]:
    """The modules an import names, dotted: each name of `from x import y` as `x.y` too, and a
    relative import from the folders above `path` (part 7's review)."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    base = node.module or ""
    if node.level:
        above = path.parents[node.level - 1].parts[1:]
        base = ".".join([*above, *([base] if base else [])])
    return [base, *(f"{base}.{alias.name}" for alias in node.names)]


def importers_of(module: str, sources: list[Path] = SOURCES) -> list[Path]:
    found: list[Path] = []
    for source in sources:
        for path in sorted(source.rglob("*.py")):
            if ".venv" in path.parts or "node_modules" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            names = (f".{name}." for node in ast.walk(tree) for name in imported(node, path))
            if any(f".{module}." in name for name in names):
                found.append(path)
    return found


def test_only_the_ai_app_imports_litellm() -> None:
    outside = [
        path
        for path in importers_of("litellm")
        if DOOR not in path.parents and TESTS not in path.parents
    ]
    assert outside == [], f"LiteLLM imported outside code_api.ai: {outside}"


def test_the_door_sees_an_import_however_written(tmp_path: Path) -> None:
    """Planted (part 7, G1): `import litellm` and `from litellm.x import y` are both found."""
    (tmp_path / "a.py").write_text("import litellm\n")
    (tmp_path / "b.py").write_text("from litellm.utils import token_counter\n")
    (tmp_path / "c.py").write_text("import litellm_other\n")
    assert [path.name for path in importers_of("litellm", [tmp_path])] == ["a.py", "b.py"]
