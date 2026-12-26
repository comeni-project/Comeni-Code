"""What a page is made of (spec M4.1.2, M4B): one class per kind of block.

`Block` says what every kind must do and implements what they share; a kind is a frozen dataclass
that fills in the rest. Defining one registers it, under its kind and under the directives that
write it, so nothing else lists the kinds. The same classes are read from body.md (`body.py`),
stored, sent by the API and edited: a block's fields are its JSON.
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from functools import reduce
from operator import or_
from re import compile as pattern
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Self

from code_schema.fields import Wrong
from code_schema.math import inline_formulas
from code_schema.refs import BlockRef, ItemRef, TryRef
from code_schema.vocabulary import CALLOUT_KINDS, CalloutKind

_LETTERS = pattern(r"^[A-Za-z\s]*$")


@dataclass(frozen=True)
class Block(ABC):
    """A block of a body, or of an exam question's stem."""

    KINDS: ClassVar[dict[str, type[Block]]] = {}  # every kind, as each is defined
    DIRECTIVES: ClassVar[dict[str, type[Block]]] = {}  # and by the `:::{name}` that writes it

    in_stem: ClassVar[bool] = False  # an exam question's stem may hold it
    drafted: ClassVar[bool] = False  # a model may propose it whole (M5.2)
    said: ClassVar[str]  # in a sentence: "a callout"
    # The field written between its fences; none for one that only places something.
    carries: ClassVar[str | None] = None

    kind: str = field(kw_only=True)

    def __init_subclass__(cls, directives: tuple[str, ...] | None = None, **rest: Any) -> None:
        super().__init_subclass__(**rest)
        if (kind := cls.__dict__.get("kind")) is None:
            return  # a class kinds share, not one of them
        name = kind if isinstance(kind, str) else kind.default  # a field, until dataclass reads it
        Block.KINDS[name] = cls
        for directive in (name,) if directives is None else directives:
            Block.DIRECTIVES[directive] = cls

    @classmethod
    @abstractmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        """The block `:::{name} argument`, its inside and `:::` writes, or what is wrong with it."""

    @property
    @abstractmethod
    def label(self) -> str:
        """What names it in a list: its first line, its title, its file."""

    @property
    def directive(self) -> str:
        return self.kind

    @property
    def argument(self) -> str:
        """What follows the directive's name on its line."""
        return ""

    @property
    def text(self) -> str:
        """What it carries between its fences, whatever its kind."""
        return "" if self.carries is None else str(getattr(self, self.carries))

    @property
    def formulas(self) -> list[tuple[int, str]]:
        """Each formula in it, with the line of `text` it starts on (M6MX.3)."""
        return inline_formulas(self.text)

    def key(self, at: int) -> ItemRef:
        """What names it in its node, at place `at`: verdicts, scores and origins hold to it."""
        return BlockRef(at)

    @property
    def figures(self) -> tuple[str, ...]:
        """The figures it places, by stem."""
        return ()

    @property
    def images(self) -> tuple[str, ...]:
        """The image files it places."""
        return ()

    @property
    def signature(self) -> str:
        """What makes it this block, to match two versions of a page (M4RS.2)."""
        return "\n".join(value for name, value in self.json.items() if name != "kind")

    @property
    def json(self) -> dict[str, str]:
        """As the index stores it and the API sends it (spec M4B.5)."""
        return {"kind": self.kind} | {
            each.name: getattr(self, each.name) for each in fields(self) if each.name != "kind"
        }

    @staticmethod
    def of(stored: Mapping[str, Any]) -> Block:
        """The inverse of `json`. A kind or a field this format does not write is an error, never a
        guess."""
        kind = Block.KINDS.get(str(stored.get("kind")))
        if kind is None:
            raise ValueError(
                f"a stored block of kind {stored.get('kind')!r} is not one this format writes"
            )
        given = {name: value for name, value in stored.items() if name != "kind"}
        wanted = {each.name for each in fields(kind)} - {"kind"}
        if given.keys() != wanted or not all(isinstance(value, str) for value in given.values()):
            raise ValueError(f"a {kind.__name__} is stored as {', '.join(sorted(wanted))}, as text")
        return kind(**given)._checked()

    def _checked(self) -> Self:
        """Itself, or a ValueError when a stored field holds what its kind never writes."""
        return self

    def write(self, newline: str) -> str:
        argument = f" {self.argument}" if self.argument else ""
        return f":::{{{self.directive}}}{argument}{newline}{self.text}:::{newline}"


@dataclass(frozen=True)
class Titled(Block):
    """Markdown under a title."""

    carries: ClassVar[str | None] = "markdown"

    title: str
    markdown: str

    @property
    def argument(self) -> str:
        return self.title

    @property
    def label(self) -> str:
        return self.title


@dataclass(frozen=True)
class Captioned(Block):
    """A file of the node's, placed with a caption."""

    carries: ClassVar[str | None] = "caption"
    in_stem: ClassVar[bool] = True
    no_file: ClassVar[Wrong]
    no_caption: ClassVar[str]  # its code

    file: str
    caption: str

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        if not argument:
            return cls.no_file
        if not inner.strip():
            return Wrong(cls.no_caption, f"the {name} {argument} has no caption")
        return cls(argument, inner)  # type: ignore[call-arg]  # each kind names itself

    @property
    def argument(self) -> str:
        return self.file

    @property
    def label(self) -> str:
        return self.file


@dataclass(frozen=True)
class TextBlock(Block, directives=()):
    """Markdown: everything between the directives."""

    carries: ClassVar[str | None] = "markdown"
    in_stem: ClassVar[bool] = True
    drafted: ClassVar[bool] = True
    said: ClassVar[str] = "text"

    markdown: str
    kind: Literal["text"] = field(default="text", kw_only=True)

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        return cls(inner)

    @property
    def label(self) -> str:
        line = next((line for line in self.markdown.splitlines() if line.strip()), "")
        return line.lstrip("#>*-+ ").strip()

    def write(self, newline: str) -> str:
        return self.markdown


@dataclass(frozen=True)
class TryBlock(Block):
    """Where a try question sits; the question itself is in node.yaml."""

    said: ClassVar[str] = "a try question"

    question: str
    kind: Literal["try"] = field(default="try", kw_only=True)

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        if not argument:
            return Wrong("CS0410", ":::{try} names no question")
        if inner.strip():
            return Wrong("CS0409", f":::{{try}} {argument} places a question; it holds nothing")
        return cls(argument)

    @property
    def argument(self) -> str:
        return self.question

    def key(self, at: int) -> ItemRef:
        return TryRef(self.question)

    @property
    def label(self) -> str:
        return self.question


@dataclass(frozen=True)
class CalloutBlock(Titled, directives=CALLOUT_KINDS):
    """A boxed note, written by its own kind: `:::{misconception} TPM is not a count`."""

    drafted: ClassVar[bool] = True
    said: ClassVar[str] = "a callout"

    callout: CalloutKind
    kind: Literal["callout"] = field(default="callout", kw_only=True)

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        if not inner.strip():
            return Wrong("CS0411", f"the {name} callout is empty")
        return cls(title=argument, markdown=inner, callout=_callout(name))

    def _checked(self) -> Self:
        _callout(self.callout)
        return self

    @property
    def directive(self) -> str:
        return self.callout


def _callout(name: str) -> CalloutKind:
    for kind in CALLOUT_KINDS:
        if kind == name:
            return kind
    raise ValueError(f"a stored block of kind callout {name!r} is not one this format writes")


@dataclass(frozen=True)
class SequenceBlock(Block):
    """DNA, RNA or protein letters, drawn in groups of ten (M4.8c spec, M4Q.2)."""

    carries: ClassVar[str | None] = "letters"
    in_stem: ClassVar[bool] = True
    drafted: ClassVar[bool] = True
    said: ClassVar[str] = "a sequence"

    letters: str
    kind: Literal["sequence"] = field(default="sequence", kw_only=True)

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        if argument:
            return Wrong("CS0418", ":::{sequence} takes no title")
        if not inner.strip():
            return Wrong("CS0417", "the sequence block is empty")
        if not _LETTERS.match(inner):
            return Wrong("CS0416", "a sequence block holds only letters, spaces and line breaks")
        return cls(inner)

    @property
    def label(self) -> str:
        return self.letters


@dataclass(frozen=True)
class MathBlock(Block):
    """A display formula in TeX, drawn by KaTeX (M6.2 spec, M6MX.1)."""

    carries: ClassVar[str | None] = "tex"
    in_stem: ClassVar[bool] = True
    drafted: ClassVar[bool] = True
    said: ClassVar[str] = "a formula"

    tex: str
    kind: Literal["math"] = field(default="math", kw_only=True)

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        if argument:
            return Wrong("CS0425", ":::{math} takes no title")
        if not inner.strip():
            return Wrong("CS0419", "the math block is empty")
        return cls(inner)

    @property
    def label(self) -> str:
        return self.tex

    @property
    def formulas(self) -> list[tuple[int, str]]:
        return [(0, self.tex)]


@dataclass(frozen=True)
class ExampleBlock(Titled):
    """A worked example, read step by step, never run (M6MX.2)."""

    drafted: ClassVar[bool] = True
    said: ClassVar[str] = "an example"

    kind: Literal["example"] = field(default="example", kw_only=True)

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        if not argument:
            return Wrong("CS0420", ":::{example} needs a title: what the example shows")
        if not inner.strip():
            return Wrong("CS0421", "the example is empty")
        return cls(argument, inner)


@dataclass(frozen=True)
class ImageBlock(Captioned):
    """An image from the node's images/ folder (M6.3 spec, M6IM.1)."""

    said: ClassVar[str] = "an image"
    no_file: ClassVar[Wrong] = Wrong("CS0426", ":::{image} names no file: `:::{image} graph.png`")
    no_caption: ClassVar[str] = "CS0427"

    kind: Literal["image"] = field(default="image", kw_only=True)

    @property
    def images(self) -> tuple[str, ...]:
        return (self.file,)


@dataclass(frozen=True)
class FigureBlock(Captioned):
    """A figure from the node's figures/ folder, by its stem (M6.4 spec, M6FG.1)."""

    said: ClassVar[str] = "a figure"
    no_file: ClassVar[Wrong] = Wrong(
        "CS0428", ":::{figure} names no figure: `:::{figure} kmer-counts`"
    )
    no_caption: ClassVar[str] = "CS0429"

    kind: Literal["figure"] = field(default="figure", kw_only=True)

    @property
    def figures(self) -> tuple[str, ...]:
        return (self.file,)


@dataclass(frozen=True)
class ProblemBlock(Block):
    """Where the node's problem sits (M6.7 spec, M6PR.3); the problem is problem.yaml."""

    said: ClassVar[str] = "a problem"

    kind: Literal["problem"] = field(default="problem", kw_only=True)

    @classmethod
    def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
        if argument or inner.strip():
            return Wrong("CS1108", ":::{problem} holds nothing: the problem is problem.yaml")
        return cls()

    @property
    def label(self) -> str:
        return "Problem"


# The kinds as one type, for a schema that says which there are: read from the classes, so a new one
# needs nothing here. To a type checker it is a `Block`.
if TYPE_CHECKING:
    AnyBlock = Block
else:
    AnyBlock = reduce(or_, Block.KINDS.values())
