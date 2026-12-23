"""Which app may use which, and who writes a state (part 10 spec, A3, A4, A6).

The graph and the writers are written once, here, as `purity.py` holds its allowlists. A new edge or
writer is a reviewed change to this file. The scan is static and partial: it reads imports, function
bodies and attribute names, and cannot follow a value to its type. A related manager is matched by
its `related_name`, so one declared without a name is missed; the run-time write guard (A6) covers
what this cannot.
"""

import ast
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from places import REPO

ROOT = REPO / "apps/api/src/code_api"

# Each app and the apps its models, services and schemas may use (A3.1). `api.py` may use any.
NEEDS: Mapping[str, frozenset[str]] = {
    "accounts": frozenset(),
    "jobs": frozenset({"accounts"}),
    "ai": frozenset({"accounts", "jobs"}),
    "content": frozenset({"accounts", "ai"}),
    "learning": frozenset({"accounts", "content"}),
    "drafts": frozenset({"accounts", "content"}),
    "landing": frozenset({"accounts", "content", "drafts"}),
    "assist": frozenset({"accounts", "ai", "jobs", "content", "drafts"}),
    "review": frozenset({"accounts", "content", "drafts", "landing", "assist"}),
    "requests": frozenset({"accounts", "ai", "jobs", "content", "drafts"}),
    "tracks": frozenset({"accounts", "ai", "jobs", "content"}),
    "health": frozenset({"accounts", "ai", "content", "jobs", "landing"}),
}

# The apps the guard holds so far: each joins as it is built (part 10 plan); at the end, all.
MOVED: frozenset[str] = frozenset(NEEDS)

# Whether `code_api/api.py` and `celery.py` mount what each app registers (part 10, the last task).
SHELL_HELD = False

# Modules any app may import: the shared ground under every app (A3).
SHARED = frozenset({"errors", "codec", "rates", "redis", "vocabulary", "config", "celery"})

# An app's public modules (A3.2); `accounts.access` only for the top layer.
PUBLIC = frozenset({"services", "schemas"})
TOP_ONLY = {"accounts": frozenset({"access"})}

# Files that are the top layer (A3.3): routes, and allauth calling in.
TOP = frozenset({"api.py", "adapter.py", "forms.py"})

# The one writer of each state field (A4): the functions, by module, that may write it.
WRITERS: Mapping[str, frozenset[str]] = {
    "state": frozenset(
        {
            "code_api.jobs.lifecycle",
            "code_api.drafts._moves",
            "code_api.landing._batch._set",
            "code_api.tracks._writing",
            "code_api.requests._decisions._decided",
        }
    ),
    "outcome": frozenset({"code_api.assist._accepting"}),
}

# The apps whose models hold those fields. Elsewhere `state` and `outcome` are other things (a
# settings check's outcome, an index build's), so the writer check reads only these.
WRITTEN_IN = frozenset({"jobs", "drafts", "landing", "assist", "review", "requests", "tracks"})


@dataclass
class Findings:
    edges: list[str] = field(default_factory=list)
    private: list[str] = field(default_factory=list)
    inside: list[str] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)


def app_of(path: Path, root: Path) -> str | None:
    parts = path.relative_to(root).parts
    return parts[0] if len(parts) > 1 else None


def files(root: Path, apps: frozenset[str]) -> Iterator[tuple[str, Path]]:
    for path in sorted(root.rglob("*.py")):
        app = app_of(path, root)
        if app in apps and "migrations" not in path.parts:
            yield app, path


def dotted(path: Path, root: Path) -> str:
    rel = path.relative_to(root.parent).with_suffix("")
    parts = [p for p in rel.parts if p != "__init__"]
    return ".".join(parts)


def exported(root: Path, app: str, module: str) -> frozenset[str] | None:
    """The names in a public module's `__all__`, or None when it has none."""
    path = root / app / f"{module}.py"
    if not path.exists():
        return None
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets
        ):
            value = node.value
            if isinstance(value, ast.List | ast.Tuple):
                return frozenset(
                    e.value
                    for e in value.elts
                    if isinstance(e, ast.Constant) and isinstance(e.value, str)
                )
    return None


def related_names(root: Path, apps: frozenset[str]) -> dict[str, set[str]]:
    """Each `related_name` and the apps that declare it on their own models."""
    found: dict[str, set[str]] = {}
    for app, path in files(root, apps):
        if path.name != "models.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.keyword) or node.arg != "related_name":
                continue
            if isinstance(node.value, ast.Constant) and node.value.value != "+":
                found.setdefault(str(node.value.value), set()).add(app)
    return found


def own_fields(root: Path, apps: frozenset[str]) -> dict[str, set[str]]:
    """Each app's model field names. A name that is some model's field is read as that field (a
    row's, handed out by its app), never as another app's manager: partial, by name."""
    found: dict[str, set[str]] = {}
    for app, path in files(root, apps):
        if path.name != "models.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.Assign):
                        for target in item.targets:
                            if isinstance(target, ast.Name):
                                found.setdefault(app, set()).add(target.id)
    return found


def _ready_methods(tree: ast.Module) -> set[ast.AST]:
    return {
        item
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
        for item in node.body
        if isinstance(item, ast.FunctionDef) and item.name == "ready"
    }


def _writes(node: ast.AST, fields: frozenset[str]) -> Iterator[str]:
    if isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for target in targets:
            elts = target.elts if isinstance(target, ast.Tuple) else [target]
            for elt in elts:
                if isinstance(elt, ast.Attribute) and elt.attr in fields:
                    yield elt.attr
    makers = {"create", "update", "get_or_create", "update_or_create"}
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in makers
    ):
        for keyword in node.keywords:
            if keyword.arg in fields:
                yield keyword.arg


def scan(root: Path = ROOT, apps: frozenset[str] = MOVED) -> Findings:
    found = Findings()
    names = related_names(root, apps)
    fields = own_fields(root, frozenset(NEEDS))
    for app, path in files(root, apps):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        where = path.relative_to(root.parent)
        top = path.name in TOP or "api" in path.relative_to(root / app).parts[:-1]
        ready = _ready_methods(tree)
        imported_models: dict[str, str] = {}
        module = dotted(path, root)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.startswith("code_api.")
            ):
                parts = node.module.split(".")
                other = parts[1]
                if other == app or other in SHARED or other not in NEEDS:
                    continue
                if not top and other not in NEEDS.get(app, frozenset()):
                    found.edges.append(f"{where}:{node.lineno}: {app} → {other}")
                if other not in apps:
                    continue  # its interface is held once it is moved (part 10 plan)
                public = PUBLIC | (TOP_ONLY.get(other, frozenset()) if top else frozenset())
                target = parts[2] if len(parts) > 2 else None
                if target is None:  # `from code_api.x import services`: the modules themselves
                    named = [alias.name for alias in node.names if alias.name not in public]
                    if named:
                        found.private.append(f"{where}:{node.lineno}: {node.module}.{named[0]}")
                    continue
                if target not in public:
                    found.private.append(f"{where}:{node.lineno}: {node.module}")
                    continue
                listed = exported(root, other, target)
                for alias in node.names:
                    if listed is not None and alias.name not in listed:
                        found.private.append(f"{where}:{node.lineno}: {node.module}.{alias.name}")
                    imported_models[alias.asname or alias.name] = other
        for function in ast.walk(tree):
            if (
                not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef)
                or function in ready
            ):
                continue
            for node in ast.walk(function):
                if isinstance(node, ast.ImportFrom | ast.Import):
                    modules = (
                        [node.module or ""]
                        if isinstance(node, ast.ImportFrom)
                        else [a.name for a in node.names]
                    )
                    if any(m.startswith("code_api") for m in modules):
                        found.inside.append(f"{where}:{node.lineno}")
            writer = f"{module}.{function.name}"
            for node in ast.walk(function) if app in WRITTEN_IN else ():
                for written in _writes(node, frozenset(WRITERS)):
                    allowed = WRITERS[written]
                    if not any(
                        writer == w or writer.startswith(w + ".") or module == w for w in allowed
                    ):
                        found.writes.append(
                            f"{where}:{getattr(node, 'lineno', 0)}: {written} in {function.name}"
                        )
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                value = node.value
                theirs = isinstance(value, ast.Name) and imported_models.get(value.id, app) != app
                if node.attr == "objects" and theirs:
                    found.tables.append(f"{where}:{node.lineno}: {ast.unparse(value)}.objects")
                owners = names.get(node.attr)
                field = any(node.attr in names_ for names_ in fields.values())
                if owners and app not in owners and not field:
                    found.tables.append(
                        f"{where}:{node.lineno}: .{node.attr} ({', '.join(sorted(owners))})"
                    )
    return found
