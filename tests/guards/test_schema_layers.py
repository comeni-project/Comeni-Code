"""code-schema's modules import downward (#596: layers, not ten packages). The layers are written
once, lowest first: a module imports only modules of a lower layer — at its top, under
`TYPE_CHECKING` or inside a function alike — so there is no loop, and a new module is placed on
purpose. A layer becomes its own package only when something outside depends on it alone."""

import ast
from pathlib import Path

from places import REPO

SCHEMA = REPO / "packages" / "code-schema" / "src" / "code_schema"

LAYERS: tuple[tuple[str, ...], ...] = (
    # Words, codes and the plain values every other module names.
    ("diagnostics", "fences", "fields", "levels", "refs", "vocabulary"),
    ("math", "node_fields", "problems", "reference"),
    # A body's blocks, a node's files, YAML read with its lines.
    ("blocks", "files", "yaml_lines"),
    ("body", "figures", "names", "problem_file", "providers", "records", "regions"),
    # What a question holds, and the records beside it.
    ("answers", "images", "links", "resources"),
    ("questions", "variants"),
    ("exam",),
    ("figure_answers", "question_rules", "provenance"),
    # A node, read whole; then what is done with nodes.
    ("node",),
    ("advice", "edits", "graph", "writer"),
    ("content",),
    ("history", "packages"),
    ("cli",),
)


def imports(source: str, package: str = "code_schema") -> set[str]:
    """Every module of the package `source` imports, wherever the import stands and however it is
    written: `from code_schema.x import`, `from code_schema import x`, `import code_schema.x`, and
    a relative `from .x import`."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level > 0:
                found |= {module.split(".")[0]} if module else {a.name for a in node.names}
            elif module.startswith(f"{package}."):
                found.add(module.split(".")[1])
            elif module == package:
                found |= {a.name for a in node.names}
        elif isinstance(node, ast.Import):
            found |= {a.name.split(".")[1] for a in node.names if a.name.startswith(f"{package}.")}
    return found


def problems(root: Path = SCHEMA, layers: tuple[tuple[str, ...], ...] = LAYERS) -> list[str]:
    layer = {name: at for at, names in enumerate(layers) for name in names}
    modules = {p.stem for p in root.glob("*.py") if p.stem != "__init__"}
    found = [f"{m} is in no layer" for m in sorted(modules - set(layer))]
    found += [f"{m} is not a module" for m in sorted(set(layer) - modules)]
    for module in sorted(modules & set(layer)):
        for imported in sorted(imports((root / f"{module}.py").read_text(encoding="utf-8"))):
            if imported in layer and imported != module and layer[imported] >= layer[module]:
                found.append(f"{module} imports {imported}, not below it")
    return found


def test_code_schemas_modules_import_downward() -> None:
    assert problems() == []


def test_it_sees_an_import_upward_however_it_is_written(tmp_path: Path) -> None:
    (tmp_path / "low.py").write_text(
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from code_schema.high import X\n"
    )
    (tmp_path / "high.py").write_text("def f():\n    from code_schema.low import Y\n")
    (tmp_path / "stray.py").write_text("from code_schema import high\nfrom .low import Z\n")
    assert problems(tmp_path, (("low",), ("high",))) == [
        "stray is in no layer",
        "low imports high, not below it",
    ]
    assert imports("from code_schema import high\nfrom .low import Z\n") == {"high", "low"}
