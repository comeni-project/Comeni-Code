"""One item of a node, named (part 7 spec, E2): a block, a question, a resource, a figure.

Verdicts, scores, proposals and AI receipts hold an item by its ref, written as text (`block/3`,
`exam/tpm-or-count`). This module is the only place that text is cut or joined: a kind is a class,
registered as it is defined, and finds its own item in a node.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, fields
from typing import Any, ClassVar, Protocol, Self


class _Identified(Protocol):
    @property
    def id(self) -> str: ...


class _Stemmed(Protocol):
    @property
    def stem(self) -> str: ...


class Searched(Protocol):
    """What a ref searches: a node, by the fields its items are in. Said here, so refs sit below
    every module that holds an item (#596's layers)."""

    @property
    def blocks(self) -> Sequence[object]: ...
    @property
    def resources(self) -> Sequence[object]: ...
    @property
    def questions(self) -> Sequence[_Identified]: ...
    @property
    def exam(self) -> Sequence[_Identified]: ...
    @property
    def figures(self) -> Sequence[_Stemmed]: ...
    @property
    def problem(self) -> object | None: ...


_PLACE = re.compile(r"0|[1-9][0-9]*")
_NAME = re.compile(r"[^/\s]+")


class RefError(ValueError):
    """A text that names no item, or an item this node does not hold: its message is a sentence."""


@dataclass(frozen=True, slots=True)
class ItemRef(ABC):
    KINDS: ClassVar[dict[str, type[ItemRef]]] = {}
    kind: ClassVar[str]
    said: ClassVar[str]  # in a sentence: "block"

    def __init_subclass__(cls, **rest: Any) -> None:
        super().__init_subclass__(**rest)
        if "kind" in cls.__dict__:
            ItemRef.KINDS[cls.kind] = cls

    @staticmethod
    def parse(text: str) -> ItemRef:
        kind, slash, rest = text.partition("/")
        found = ItemRef.KINDS.get(kind)
        if found is None:
            raise RefError(f"{text!r} names no item of a node")
        names = [each.name for each in fields(found)]
        if not names and not slash:
            return found()
        if len(names) == 1 and slash:
            ref = found._read(rest)
            if ref is not None:
                return ref
        raise RefError(f"{text!r} names no {found.said}")

    @classmethod
    def _read(cls, text: str) -> Self | None:
        """The ref from what follows its slash, for a kind that has one field."""
        return None

    def __str__(self) -> str:
        values = [str(getattr(self, each.name)) for each in fields(self)]
        return "/".join([self.kind, *values])

    @abstractmethod
    def find(self, node: Searched) -> object:
        """The item in `node`, or a RefError naming what is missing."""

    def _missing(self) -> RefError:
        return RefError(f"this node has no {self.said} {str(self).partition('/')[2]}".rstrip())


@dataclass(frozen=True, slots=True)
class _Placed(ItemRef):
    """An item named by its place in a list: a block, a resource."""

    at: int

    @classmethod
    def _read(cls, text: str) -> Self | None:
        return cls(int(text)) if _PLACE.fullmatch(text) else None

    def _of[T](self, items: Sequence[T]) -> T:
        if not 0 <= self.at < len(items):
            raise self._missing()
        return items[self.at]


@dataclass(frozen=True, slots=True)
class _Named(ItemRef):
    """An item named by its id: a question, a figure's stem."""

    @classmethod
    def _read(cls, text: str) -> Self | None:
        return cls(text) if _NAME.fullmatch(text) else None  # type: ignore[call-arg]


@dataclass(frozen=True, slots=True)
class NodeRef(ItemRef):
    kind: ClassVar[str] = "node"
    said: ClassVar[str] = "node"

    def find(self, node: Searched) -> Searched:
        return node


@dataclass(frozen=True, slots=True)
class BlockRef(_Placed):
    kind: ClassVar[str] = "block"
    said: ClassVar[str] = "block"

    def find(self, node: Searched) -> object:
        return self._of(node.blocks)


@dataclass(frozen=True, slots=True)
class ResourceRef(_Placed):
    kind: ClassVar[str] = "resource"
    said: ClassVar[str] = "resource"

    def find(self, node: Searched) -> object:
        return self._of(node.resources)


@dataclass(frozen=True, slots=True)
class TryRef(_Named):
    kind: ClassVar[str] = "try"
    said: ClassVar[str] = "question"
    question: str

    def find(self, node: Searched) -> object:
        found = next((q for q in node.questions if q.id == self.question), None)
        if found is None:
            raise self._missing()
        return found


@dataclass(frozen=True, slots=True)
class ExamRef(_Named):
    kind: ClassVar[str] = "exam"
    said: ClassVar[str] = "exam question"
    question: str

    def find(self, node: Searched) -> object:
        found = next((q for q in node.exam if q.id == self.question), None)
        if found is None:
            raise self._missing()
        return found


@dataclass(frozen=True, slots=True)
class FigureRef(_Named):
    kind: ClassVar[str] = "figure"
    said: ClassVar[str] = "figure"
    stem: str

    def find(self, node: Searched) -> object:
        found = next((f for f in node.figures if f.stem == self.stem), None)
        if found is None:
            raise self._missing()
        return found


@dataclass(frozen=True, slots=True)
class ProblemRef(ItemRef):
    kind: ClassVar[str] = "problem"
    said: ClassVar[str] = "problem"

    def find(self, node: Searched) -> object:
        if node.problem is None:
            raise self._missing()
        return node.problem
