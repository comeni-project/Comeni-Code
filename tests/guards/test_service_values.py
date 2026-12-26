"""A service takes rows and returns domain values (part 10 spec, A3): `api.py` resolves ids, so no
public function of an app's `services` takes one, and none returns a response schema (an `…Out`).
An id is a parameter typed `UUID` (alone, in a list, as `*ids`); an id typed `str` or `int` is
not seen, so a resolver or a worker task that takes one is named nowhere and checked nowhere. The
exceptions are named here, each with why."""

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
    "requests.held_skeleton",
    "requests.locked",
    "requests.merge_target",
    "requests.skeleton",
    "tracks.get",
    "tracks.held",
}

# What each takes or returns for the reason given: a parameter's name, or "Out" for its answer.
NAMED: dict[str, set[str]] = {
    # ai sits below drafts, so a model call records the draft it was for by id.
    "ai.call": {"draft"},
    # A caller's idempotency key: a value it chose, not a row's id.
    "assist.send_turn": {"request_id"},
    "requests.submit": {"request_id"},
    # The index is read only: what content answers is its value, sent as it is (spec A3.2).
    "content.explore": {"Out"},
    "content.pool_out": {"Out"},
    "content.result": {"Out"},
    "content.route": {"Out"},
    "content.routes": {"Out"},
    "content.search": {"Out"},
    "content.shown": {"Out"},
    "content.suggest": {"Out"},
    "tracks.woven": {"Out"},
}

Function = ast.FunctionDef | ast.AsyncFunctionDef


def _defined(module: Path, name: str, root: Path) -> Function | ast.ClassDef | None:
    """Where `name` is defined, following `from code_api.… import name` re-exports; None when it is
    made some other way (an assignment) and so cannot be read."""
    tree = ast.parse(module.read_text(encoding="utf-8"))
    for node in tree.body:
        defines = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        if isinstance(node, defines) and node.name == name:
            return node
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("code_api."):
            for alias in node.names:
                if (alias.asname or alias.name) == name:
                    path = root.parent / Path(*node.module.split("."))
                    source = (
                        path.with_suffix(".py")
                        if path.with_suffix(".py").exists()
                        else path / "__init__.py"
                    )
                    return _defined(source, alias.name, root) if source.exists() else None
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


def _arguments(function: Function) -> list[ast.arg]:
    given = function.args
    rest = [extra for extra in (given.vararg, given.kwarg) if extra is not None]
    return [*given.posonlyargs, *given.args, *given.kwonlyargs, *rest]


def found(root: Path = ROOT, apps: frozenset[str] = MOVED) -> Iterator[str]:
    for app in sorted(apps):
        services = root / app / "services.py"
        if not services.exists():
            continue
        for name in _public(ast.parse(services.read_text(encoding="utf-8"))):
            if name.endswith("Out"):
                yield f"{app} exports a response schema: {name}"
            defined = _defined(services, name, root)
            if defined is None:
                if name[:1].islower():
                    yield f"{app}.{name} cannot be read: export the function itself"
                continue
            if isinstance(defined, ast.ClassDef) or f"{app}.{name}" in RESOLVERS:
                continue
            excused = NAMED.get(f"{app}.{name}", set())
            for argument in _arguments(defined):
                if argument.arg in excused:
                    continue
                if argument.annotation is not None and "UUID" in ast.unparse(argument.annotation):
                    yield f"{app}.{name} takes an id: {argument.arg}"
            returned = "" if defined.returns is None else ast.unparse(defined.returns)
            words = returned.replace("|", " ").replace("[", " ").replace("]", " ").split()
            if "Out" not in excused and any(word.strip("'\"").endswith("Out") for word in words):
                yield f"{app}.{name} returns a response schema: {returned}"


def test_services_take_rows_and_return_domain_values() -> None:
    assert list(found()) == []


PLANTED = """
from uuid import UUID

def by_id(identity: UUID) -> None: ...
async def later(*ids: UUID) -> None: ...
def answer() -> "ThingOut": ...
fetch = by_id

__all__ = ["ThingOut", "answer", "by_id", "fetch", "later"]
"""


def test_it_is_watched_failing_on_a_planted_app(tmp_path: Path) -> None:
    root = tmp_path / "code_api"
    (root / "planted").mkdir(parents=True)
    (root / "planted" / "services.py").write_text(PLANTED, encoding="utf-8")
    assert sorted(found(root, frozenset({"planted"}))) == [
        "planted exports a response schema: ThingOut",
        "planted.answer returns a response schema: 'ThingOut'",
        "planted.by_id takes an id: identity",
        "planted.fetch cannot be read: export the function itself",
        "planted.later takes an id: ids",
    ]
