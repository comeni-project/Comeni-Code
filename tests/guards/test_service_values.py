"""A service takes rows and returns domain values (part 10 spec, A3): `api.py` resolves ids, so no
public function of an app's `services` takes one, and none returns a response schema (an `…Out`).
The exceptions are named here, each with why."""

import ast
from collections.abc import Iterator
from pathlib import Path

from guards.apps import MOVED, ROOT

# Each takes an id because turning one into a row is what it does.
RESOLVERS = {
    "accounts.active_member",
    "assist.session_of",
    "drafts.get",
    "landing.get",
    "requests.assignee",
    "requests.held",
    "requests.locked",
    "requests.merge_target",
    "requests.skeleton",
    "tracks.get",
}

# A caller's idempotency key is a value it chose, not a row's id.
KEYS = {"request_id"}

# Each takes or returns these for the reason given.
NAMED = {
    # ai sits below drafts, so a model call records the draft it was for by id.
    "ai.call": "draft",
    # The index is read only: what content answers is its value, sent as it is (spec A3.2).
    "content.explore": "Out",
    "content.pool_out": "Out",
    "content.result": "Out",
    "content.route": "Out",
    "content.routes": "Out",
    "content.search": "Out",
    "content.shown": "Out",
    "content.suggest": "Out",
    "tracks.woven": "Out",
}


def _defined(module: Path, name: str) -> ast.FunctionDef | None:
    """Where `name` is defined, following `from code_api.… import name` re-exports."""
    tree = ast.parse(module.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("code_api."):
            for alias in node.names:
                if (alias.asname or alias.name) == name:
                    path = ROOT.parent / Path(*node.module.split("."))
                    source = (
                        path.with_suffix(".py")
                        if path.with_suffix(".py").exists()
                        else path / "__init__.py"
                    )
                    return _defined(source, alias.name) if source.exists() else None
    return None


def _public(tree: ast.Module) -> list[str]:
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.List)
            and any(
                isinstance(target, ast.Name) and target.id == "__all__" for target in node.targets
            )
        ):
            return [
                element.value
                for element in node.value.elts
                if isinstance(element, ast.Constant) and isinstance(element.value, str)
            ]
    return []


def found(root: Path = ROOT) -> Iterator[str]:
    for app in sorted(MOVED):
        services = root / app / "services.py"
        if not services.exists():
            continue
        for name in _public(ast.parse(services.read_text(encoding="utf-8"))):
            if name.endswith("Out"):
                yield f"{app} exports a response schema: {name}"
            function = _defined(services, name)
            if function is None or f"{app}.{name}" in RESOLVERS:
                continue
            arguments = [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]
            excused = NAMED.get(f"{app}.{name}")
            for argument in arguments:
                if argument.arg in KEYS or argument.arg == excused:
                    continue
                if argument.annotation is not None and "UUID" in ast.unparse(argument.annotation):
                    yield f"{app}.{name} takes an id: {argument.arg}"
            returned = "" if function.returns is None else ast.unparse(function.returns)
            if excused != "Out" and any(
                part.endswith("Out")
                for part in returned.replace("|", " ").replace("[", " ").replace("]", " ").split()
            ):
                yield f"{app}.{name} returns a response schema: {returned}"


def test_services_take_rows_and_return_domain_values() -> None:
    assert list(found()) == []
