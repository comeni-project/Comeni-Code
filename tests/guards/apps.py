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
    "installation": frozenset(),
    "accounts": frozenset({"installation"}),
    "jobs": frozenset({"accounts"}),
    "ai": frozenset({"accounts", "jobs"}),
    "content": frozenset({"accounts", "ai"}),
    "learning": frozenset({"accounts", "content"}),
    "drafts": frozenset({"accounts", "content"}),
    "landing": frozenset({"accounts", "content", "drafts", "installation"}),
    "assist": frozenset({"accounts", "ai", "jobs", "content", "drafts"}),
    "review": frozenset({"accounts", "content", "drafts", "landing", "assist"}),
    "requests": frozenset({"accounts", "ai", "jobs", "content", "drafts"}),
    "tracks": frozenset({"accounts", "ai", "jobs", "content"}),
    "backups": frozenset({"accounts", "content"}),
    "health": frozenset({"accounts", "ai", "content", "jobs", "landing"}),
}

# The apps the guard holds so far: each joins as it is built (part 10 plan); at the end, all.
MOVED: frozenset[str] = frozenset(NEEDS)

# Whether `code_api/api.py` and `celery.py` mount what each app registers (part 10, the last task).
SHELL_HELD = True

# Modules any app may import: the shared ground under every app (A3).
SHARED = frozenset(
    {
        "errors",
        "site",
        "mounts",
        "notices",
        "steps",
        "codec",
        "rates",
        "sorting",
        "secrets",
        "redis",
        "vocabulary",
        "config",
        "celery",
    }
)

# An app's public modules (A3.2); `accounts.access` only for the top layer.
PUBLIC = frozenset({"services", "schemas"})
TOP_ONLY = {"accounts": frozenset({"access"})}

# Files that are the top layer (A3.3): routes, and allauth calling in.
TOP = frozenset({"api.py", "adapter.py", "forms.py"})

# The one writer of each state (A4): by the app whose code writes the field, the functions that may.
# A field of these apps written anywhere else (an attribute, a tuple target, `setattr` with the
# field's name, `state=` in `create` or `update`) is a finding.
WRITERS: Mapping[tuple[str, str], frozenset[str]] = {
    # Who has a role and who may sign in; a removal wipes the row, a first operator is made whole.
    ("accounts", "role"): frozenset(
        {
            "code_api.accounts.people._change",
            "code_api.accounts.account.anonymise",
            "code_api.accounts.models.create_superuser",
        }
    ),
    ("accounts", "is_active"): frozenset(
        {"code_api.accounts.people._change", "code_api.accounts.account.anonymise"}
    ),
    # moving_all only copies what done wrote onto the caller's drafts, from the rows it locked.
    ("drafts", "state"): frozenset(
        {"code_api.drafts._moves.done", "code_api.drafts._moves.moving_all"}
    ),
    ("landing", "state"): frozenset({"code_api.landing._batch._set"}),
    ("tracks", "state"): frozenset({"code_api.tracks._moves.moved"}),
    ("requests", "state"): frozenset({"code_api.requests._moves.decided"}),
    ("assist", "outcome"): frozenset(
        {"code_api.assist._accepting._accepted", "code_api.assist._accepting._discarded"}
    ),
    ("jobs", "state"): frozenset(
        f"code_api.jobs.lifecycle.{name}"
        for name in (
            "claim",
            "finish_if_running",
            "finish",
            "fail_unclaimed",
            "cancel",
            "mark_stuck",
        )
    ),
}
# Apps whose field names are other things elsewhere: a model prompt has a `role` too. Theirs are
# read in their own code only, and only theirs there; the run-time guard (A6) sees another app
# writing their table.
LOCAL = frozenset({"accounts"})


def fields_held(app: str) -> frozenset[str]:
    """The fields the writer check looks for in an app's code."""
    return frozenset(field for held, field in WRITERS if held == app or not {held, app} & LOCAL)


# Every state's writer: those that may name a field by a variable or spread fields in.
ANY_WRITER = frozenset(writer for writers in WRITERS.values() for writer in writers)
# Modules whose dicts go outward, where "state" is another's word: an API answer, GitHub's.
OUTWARD = ("/api.py", "/schemas.py", "/account_api.py", "landing/_github.py")

# Each log is made only by its state's writer (A4): the event a move writes with its state.
LOGS: Mapping[str, frozenset[str]] = {
    "AccessEvent": frozenset(
        {"code_api.accounts.people._keep", "code_api.accounts.models.create_superuser"}
    ),
    "DraftEvent": frozenset({"code_api.drafts._moves.done", "code_api.drafts._moves.opened"}),
    "RequestDecision": frozenset({"code_api.requests._moves.decided"}),
    "TextReviewEvent": frozenset({"code_api.tracks._moves.moved"}),
}

# The apps whose models hold those fields. Elsewhere `state` and `outcome` are other things (a
# settings check's outcome, an index build's), so the writer check reads only these.
WRITTEN_IN = frozenset(
    {"accounts", "jobs", "drafts", "landing", "assist", "review", "requests", "tracks"}
)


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


def _handed(node: ast.AST) -> bool:
    """A dict, or a call that builds one or a row: what an outward module may key by state (an
    answer's field, GitHub's). Partial: such a dict handed on to a writing helper is not seen."""
    return isinstance(node, ast.Dict) or (
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    )


def _writes(node: ast.AST, fields: frozenset[str]) -> Iterator[str]:
    if isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for target in targets:
            elts = target.elts if isinstance(target, ast.Tuple) else [target]
            for elt in elts:
                if isinstance(elt, ast.Attribute) and elt.attr in fields:
                    yield elt.attr
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "setattr":
        named = node.args[1] if len(node.args) > 1 else None
        if isinstance(named, ast.Constant) and named.value in fields:
            yield str(named.value)
        elif named is not None and not isinstance(named, ast.Constant):
            yield "a field named by a variable"
    # A state handed to something that writes it: a dict's key (states and writers spec, S5).
    if isinstance(node, ast.Dict):
        for key in node.keys:
            if isinstance(key, ast.Constant) and key.value in fields:
                yield str(key.value)
    makers = {"create", "update", "get_or_create", "update_or_create"}
    # A row built with its state (`Draft(state=…)`), and a state handed over as `dict(state=…)`; a
    # `Q(state=…)` only asks.
    built = (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and (node.func.id == "dict" or node.func.id[:1].isupper())
        and node.func.id != "Q"
    )
    if built:
        assert isinstance(node, ast.Call)
        for keyword in node.keywords:
            if keyword.arg in fields:
                yield keyword.arg
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in makers
    ):
        for keyword in node.keywords:
            if keyword.arg in fields:
                yield keyword.arg
            elif keyword.arg is None:
                yield "fields spread into a write"


def _made_log(node: ast.AST) -> str | None:
    """The log a `<Log>.objects.create(...)` makes, if it is one of `LOGS`."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return None
    manager = node.func.value
    if node.func.attr != "create" or not isinstance(manager, ast.Attribute):
        return None
    if manager.attr != "objects" or not isinstance(manager.value, ast.Name):
        return None
    return manager.value.id if manager.value.id in LOGS else None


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
        aliases: dict[str, str] = {}  # `from code_api.x import services as x`: x is app x's
        module = dotted(path, root)
        for node in ast.walk(tree):
            # `import code_api.x._y` written whole, or `from code_api import x`, names another
            # app's module directly: an edge, and private unless it is the app's public module
            # (part 7, G1 and its review).
            whole = (
                [alias.name for alias in node.names]
                if isinstance(node, ast.Import)
                else [f"code_api.{alias.name}" for alias in node.names]
                if isinstance(node, ast.ImportFrom) and node.module == "code_api" and not node.level
                else None
            )
            if whole is not None and isinstance(node, ast.Import | ast.ImportFrom):
                for name in whole:
                    parts = name.split(".")
                    if len(parts) < 2 or parts[0] != "code_api":
                        continue
                    other = parts[1]
                    if other == app or other in SHARED or other not in NEEDS:
                        continue
                    if not top and other not in NEEDS.get(app, frozenset()):
                        found.edges.append(f"{where}:{node.lineno}: {app} → {other}")
                    public = PUBLIC | (TOP_ONLY.get(other, frozenset()) if top else frozenset())
                    if other in apps and (len(parts) < 3 or parts[2] not in public):
                        found.private.append(f"{where}:{node.lineno}: {name}")
                continue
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
                    for alias in node.names:
                        aliases[alias.asname or alias.name] = other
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
                line = getattr(node, "lineno", 0)
                for written in _writes(node, fields_held(app)):
                    # A field named by a variable, or spread in, is fine only in a writer; a
                    # state's key in a dict, only where the dict goes outward (OUTWARD).
                    allowed = WRITERS.get((app, written), ANY_WRITER)
                    outward = _handed(node) and str(where).endswith(OUTWARD)
                    if writer not in allowed and not outward:
                        found.writes.append(f"{where}:{line}: {written} in {function.name}")
                made = _made_log(node)
                if made is not None and writer not in LOGS[made]:
                    found.writes.append(f"{where}:{line}: a {made} in {function.name}")
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                value = node.value
                theirs = (
                    isinstance(value, ast.Name) and imported_models.get(value.id, app) != app
                ) or (
                    isinstance(value, ast.Attribute)
                    and isinstance(value.value, ast.Name)
                    and aliases.get(value.value.id, app) != app
                )
                if node.attr == "objects" and theirs:
                    found.tables.append(f"{where}:{node.lineno}: {ast.unparse(value)}.objects")
                owners = names.get(node.attr)
                field = any(node.attr in names_ for names_ in fields.values())
                if owners and app not in owners and not field:
                    found.tables.append(
                        f"{where}:{node.lineno}: .{node.attr} ({', '.join(sorted(owners))})"
                    )
    return found
