"""An answer kind decides what its kind decides (part 2 of the second audit, spec K1): no module but
`answers.py` asks which kind an answer is, by its class (`isinstance`, a `case`) or, in
code-schema, by its kind's word. `Varied` is not a kind but a question a kit draws, and may be
asked about."""

import ast

from places import REPO

KINDS = {"ChoiceAnswer", "NumberAnswer", "SequenceAnswer", "OrderAnswer", "FigureAnswer"}
WORDS = {"choice", "number", "sequence", "order", "figure"}
HOME = "code_schema/answers.py"
SCHEMA = REPO / "packages" / "code-schema" / "src" / "code_schema"
SOURCES = [*REPO.glob("packages/*/src/**/*.py"), *(REPO / "apps/api/src").rglob("*.py")]


def _names(node: ast.expr, aliases: dict[str, str]) -> set[str]:
    """The class names `node` stands for: a name, `module.Name`, an alias, a tuple or union."""
    if isinstance(node, ast.Tuple):
        return {name for each in node.elts for name in _names(each, aliases)}
    if isinstance(node, ast.BinOp):
        return _names(node.left, aliases) | _names(node.right, aliases)
    if isinstance(node, ast.Attribute):
        return {node.attr}
    return {aliases.get(node.id, node.id)} if isinstance(node, ast.Name) else set()


def _aliases(tree: ast.Module) -> dict[str, str]:
    return {
        alias.asname: alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.asname
    }


def _said(node: ast.expr, words: set[str]) -> bool:
    if isinstance(node, ast.Constant):
        return node.value in words
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        values = [e.value for e in node.elts if isinstance(e, ast.Constant)]
        return bool(values) and len(values) == len(node.elts) and set(values) <= words
    return False


def _kind(node: ast.expr) -> bool:
    return (isinstance(node, ast.Attribute) and node.attr in {"kind", "asks"}) or (
        isinstance(node, ast.Name) and node.id == "kind"
    )


def asked(source: str, *, words: set[str]) -> list[int]:
    """Each line that asks an answer's kind: by class (`isinstance`, `issubclass`, `type(x) is`,
    a `case`), and by a kind's word compared with a `kind` (or a set, tuple or list of them)."""
    tree = ast.parse(source)
    aliases = _aliases(tree)
    found = []
    for node in ast.walk(tree):
        if (
            (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in {"isinstance", "issubclass"}
                and len(node.args) == 2
                and _names(node.args[1], aliases) & KINDS
            )
            or isinstance(node, ast.MatchClass)
            and _names(node.cls, aliases) & KINDS
        ):
            found.append(node.lineno)
        elif isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            typed = any(
                isinstance(s, ast.Call) and isinstance(s.func, ast.Name) and s.func.id == "type"
                for s in sides
            )
            if (
                typed
                and any(_names(s, aliases) & KINDS for s in sides)
                or words
                and any(_kind(s) for s in sides)
                and any(_said(s, words) for s in sides)
            ):
                found.append(node.lineno)
        elif words and isinstance(node, ast.Set) and _said(node, words):
            found.append(node.lineno)
    return sorted(set(found))


def found() -> list[str]:
    left = []
    for path in sorted(SOURCES):
        name = str(path.relative_to(REPO))
        if name.endswith(HOME) or "migrations" in path.parts:
            continue
        # Answers' words mean answers in code-schema and the API; in the API "figure" is also a
        # proposal's kind (part 3 makes those classes), and other packages' kinds are their own
        # (JSON Schema's types, a table's columns).
        api = path.is_relative_to(REPO / "apps/api/src")
        words = WORDS if path.is_relative_to(SCHEMA) else WORDS - {"figure"} if api else set()
        lines = asked(path.read_text(encoding="utf-8"), words=words)
        left += [f"{name}:{line}" for line in lines]
    return left


def test_the_guard_sees_a_kind_asked() -> None:
    planted = (
        "if isinstance(a, (ChoiceAnswer, Varied)):\n    pass\n"
        "match a:\n    case FigureAnswer(figure=f):\n        pass\n"
        'if a.kind == "choice":\n    pass\n'
        'rule = frozenset({"order"})\n'
        'if block.kind == "text":\n    pass\n'
        "if isinstance(a, answers.NumberAnswer):\n    pass\n"
        "from code_schema.answers import OrderAnswer as O\nif type(a) is O:\n    pass\n"
        'if q.kind in ("choice", "number"):\n    pass\n'
        'if a.asks == "sequence":\n    pass\n'
    )
    assert asked(planted, words=WORDS) == [1, 4, 6, 8, 11, 14, 16, 18]
    assert asked(planted, words=set()) == [1, 4, 11, 14]


def test_no_module_but_answers_asks_an_answers_kind() -> None:
    assert found() == []
