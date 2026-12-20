"""One class is all a kind of block needs (one-representation spec, N1)."""

from collections.abc import Iterator
from dataclasses import dataclass, field, fields
from typing import Literal, Self

import pytest

from code_schema.blocks import Block, TextBlock
from code_schema.body import parse_blocks, write_blocks
from code_schema.fields import Wrong
from code_schema.vocabulary import BLOCK_KINDS


def test_every_kind_is_a_class_and_every_class_a_kind() -> None:
    assert tuple(Block.KINDS) == BLOCK_KINDS


@pytest.mark.parametrize("kind", Block.KINDS.values(), ids=list(Block.KINDS))
def test_a_kind_is_stored_as_its_fields_and_read_back(kind: type[Block]) -> None:
    given = {each.name: "word" for each in fields(kind) if each.name != "kind"}
    block = kind(**given | ({"callout": "caveat"} if "callout" in given else {}))  # type: ignore[arg-type]
    assert block.json.keys() == {"kind", *given}
    assert Block.of(block.json) == block


def test_a_stored_block_with_a_field_too_many_is_an_error() -> None:
    with pytest.raises(ValueError, match="stored as markdown"):
        Block.of({"kind": "text", "markdown": "x", "title": "y"})


@pytest.fixture
def _registry() -> Iterator[None]:
    kinds, directives = dict(Block.KINDS), dict(Block.DIRECTIVES)
    yield
    for now, before in ((Block.KINDS, kinds), (Block.DIRECTIVES, directives)):
        now.clear()
        now.update(before)


@pytest.mark.usefixtures("_registry")
def test_defining_a_kind_is_enough_to_read_write_and_store_it() -> None:
    @dataclass(frozen=True)
    class Quote(Block):
        said = "a quotation"
        who: str
        words: str
        kind: Literal["quote"] = field(default="quote", kw_only=True)  # type: ignore[assignment]

        @classmethod
        def read(cls, name: str, argument: str, inner: str) -> Self | Wrong:
            return cls(argument, inner)

        @property
        def argument(self) -> str:
            return self.who

        @property
        def text(self) -> str:
            return self.words

        @property
        def label(self) -> str:
            return f"{self.who}, quoted"

    body = "Before.\n\n:::{quote} Ada\nIt weaves.\n:::\n"
    blocks, starts, problems = parse_blocks(body, file="body.md")
    assert (problems, starts) == ([], (1, 3))
    assert blocks == (TextBlock("Before.\n\n"), Quote("Ada", "It weaves.\n"))
    assert write_blocks(blocks) == body
    assert Block.of(blocks[1].json) == blocks[1]


@pytest.mark.usefixtures("_registry")
def test_a_kind_that_leaves_something_out_cannot_be_made() -> None:
    @dataclass(frozen=True)
    class Half(Block):
        kind: Literal["half"] = field(default="half", kw_only=True)  # type: ignore[assignment]

    with pytest.raises(TypeError, match="label"):
        Half()  # type: ignore[abstract]
