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


def _names(node: ast.expr) -> set[str]:
    if isinstance(node, ast.Tuple):
        return {name for each in node.elts for name in _names(each)}
    if isinstance(node, ast.BinOp):
        return _names(node.left) | _names(node.right)
    return {node.id} if isinstance(node, ast.Name) else set()


def asked(source: str, *, words: bool) -> list[int]:
    """Each line that asks an answer's kind: by class, and with `words` by a kind's word compared
    with a `kind` (`answer.kind == "choice"`, `kind != "figure"`, a set of kind words)."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if (
            (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "isinstance"
                and len(node.args) == 2
                and _names(node.args[1]) & KINDS
            )
            or isinstance(node, ast.MatchClass)
            and _names(node.cls) & KINDS
        ):
            found.append(node.lineno)
        elif words and isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            kind = any(
                (isinstance(s, ast.Attribute) and s.attr == "kind")
                or (isinstance(s, ast.Name) and s.id == "kind")
                for s in sides
            )
            said = any(isinstance(s, ast.Constant) and s.value in WORDS for s in sides)
            if kind and said:
                found.append(node.lineno)
        elif words and isinstance(node, ast.Set) and node.elts:
            values = {e.value for e in node.elts if isinstance(e, ast.Constant)}
            if values and values <= WORDS and len(values) == len(node.elts):
                found.append(node.lineno)
    return sorted(set(found))


def found() -> list[str]:
    left = []
    for path in sorted(SOURCES):
        name = str(path.relative_to(REPO))
        if name.endswith(HOME) or "migrations" in path.parts:
            continue
        lines = asked(path.read_text(encoding="utf-8"), words=path.is_relative_to(SCHEMA))
        left += [f"{name}:{line}" for line in lines]
    return left


def test_the_guard_sees_a_kind_asked() -> None:
    planted = (
        "if isinstance(a, (ChoiceAnswer, Varied)):\n    pass\n"
        "match a:\n    case FigureAnswer(figure=f):\n        pass\n"
        'if a.kind == "choice":\n    pass\n'
        'rule = frozenset({"order"})\n'
        'if block.kind == "text":\n    pass\n'
    )
    assert asked(planted, words=True) == [1, 4, 6, 8]
    assert asked(planted, words=False) == [1, 4]


def test_no_module_but_answers_asks_an_answers_kind() -> None:
    assert found() == []
