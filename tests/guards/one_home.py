"""A closed list of words has one home (one-representation spec, N1 and N7).

Finds a list written out again: a tuple, list, set or `Literal` in Python, an array or a union in
TypeScript, holding three or more of a list's words and nothing that is not one of them. Code that
asks *which kind is this?* is not a list, and is not found here.
"""

import ast
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

ENOUGH = 3


@dataclass(frozen=True)
class Copy:
    path: Path
    line: int
    words: str  # the list's name

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: writes out {self.words} again"


def _words(nodes: list[ast.expr]) -> set[str] | None:
    """The strings these are, or None when one is something else."""
    found = {node.value for node in nodes if isinstance(node, ast.Constant)}
    texts = {value for value in found if isinstance(value, str)}
    return texts if len(texts) == len(nodes) else None


def python_lists(source: str) -> Iterator[tuple[int, set[str]]]:
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Tuple | ast.List | ast.Set) or not node.elts:
            continue
        if (words := _words(node.elts)) is not None:
            yield node.lineno, words


_ARRAY = re.compile(r"\[\s*((?:\"[^\"\n]*\"\s*,?\s*){3,})\]")
_UNION = re.compile(r"((?:\"[^\"\n]*\"\s*\|\s*){2,}\"[^\"\n]*\")")


def typescript_lists(source: str) -> Iterator[tuple[int, set[str]]]:
    for pattern in (_ARRAY, _UNION):
        for match in pattern.finditer(source):
            line = source.count("\n", 0, match.start()) + 1
            yield line, set(re.findall(r'"([^"\n]*)"', match.group(1)))


def copies(path: Path, vocabularies: Mapping[str, frozenset[str]]) -> list[Copy]:
    source = path.read_text(encoding="utf-8")
    lists = python_lists(source) if path.suffix == ".py" else typescript_lists(source)
    return [
        Copy(path, line, name)
        for line, words in lists
        for name, of in vocabularies.items()
        if len(words) >= min(ENOUGH, len(of)) and words <= of
    ]
