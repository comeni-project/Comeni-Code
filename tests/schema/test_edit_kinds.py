"""An edit is a command, and every kind carries a draft's AI origins (part 7 spec, E3).

Before, `provenance.remap` knew the edits by their function's name, and an edit it did not name was
refused at run time, only on a draft with AI text. Each kind now says how its blocks move.
"""

from collections.abc import Callable
from dataclasses import replace

import pytest
from places import SALMON

from code_schema import (
    BlockRef,
    CalloutBlock,
    ExamRef,
    FigureRef,
    ImageRecord,
    Level,
    Link,
    Node,
    NodeRef,
    TextBlock,
    read_content,
)
from code_schema.edits import (
    Accepted,
    AddExamQuestion,
    AddFigure,
    AddImage,
    DeleteBlock,
    DeleteExamQuestion,
    Edit,
    EditError,
    InsertBlock,
    MoveBlock,
    RemoveFigure,
    RemoveImage,
    RemoveProblem,
    SetFields,
    SetFigure,
    SetImageRecord,
    SetLinks,
    SetProblem,
    SetResources,
    UpdateBlock,
    UpdateExamQuestion,
)
from code_schema.provenance import Receipt, attach, items, read_provenance, write_provenance

R = "12345678-1234-4234-8234-123456789abc"
RECEIPT = Receipt("openai/local", "draft-block@1", {}, ())
IMAGE = "kmers-in-a-row.png"


def _graphs() -> Node:
    """A node with every kind of item, each bound to one receipt."""
    node = read_content(SALMON).nodes["de-bruijn-graphs"]
    for ref in items(node):
        node = attach(node, ref, R, RECEIPT)
    return node


GRAPHS = _graphs()
_SAID = TextBlock("Said.\n")
_FIGURE = next(f for f in GRAPHS.figures if f.stem == "read-tiling")
_RECORD = next(r for r in GRAPHS.images if r.file == IMAGE)
_IMAGE_AT = next(at for at, b in enumerate(GRAPHS.blocks) if b.kind == "image")

EXAMPLES: dict[str, Callable[[Node], Edit]] = {
    "set-fields": lambda node: SetFields(title="Graphs of k-mers"),
    "set-links": lambda node: SetLinks(
        link_kind="related", links=(*node.related, Link("salmon", "A reason for the test."))
    ),
    "set-resources": lambda node: SetResources(resources=node.resources[1:]),
    "insert-block": lambda node: InsertBlock(at=0, block=CalloutBlock("c", "New.\n", "caveat")),
    "update-block": lambda node: UpdateBlock(at=0, block=_SAID),
    "move-block": lambda node: MoveBlock(at=0, to=3),
    "delete-block": lambda node: DeleteBlock(at=2),
    "add-exam-question": lambda node: AddExamQuestion(
        question=replace(node.exam[0], id="another-one")
    ),
    "update-exam-question": lambda node: UpdateExamQuestion(
        question_id=node.exam[0].id, question=replace(node.exam[0], id="renamed")
    ),
    "delete-exam-question": lambda node: DeleteExamQuestion(question_id=node.exam[-1].id),
    "add-figure": lambda node: AddFigure(at=0, caption="Another.", text=_FIGURE.text),
    "set-figure": lambda node: SetFigure(stem=_FIGURE.stem, text=_FIGURE.text),
    "remove-figure": lambda node: RemoveFigure(stem="read-tiling"),
    "set-problem": lambda node: SetProblem(text=node.problem.text if node.problem else ""),
    "remove-problem": lambda node: RemoveProblem(),
    "add-image": lambda node: AddImage(
        at=0, record=replace(_RECORD, file="another.png"), caption="Another.\n"
    ),
    "set-image-record": lambda node: SetImageRecord(record=replace(_RECORD, alt="Squares.")),
    "remove-image": lambda node: RemoveImage(file=IMAGE),
}


def test_every_kind_has_an_example() -> None:
    assert set(EXAMPLES) == set(Edit.KINDS)


@pytest.mark.parametrize("kind", sorted(EXAMPLES))
def test_every_kind_carries_origins(kind: str) -> None:
    edit = EXAMPLES[kind](GRAPHS)
    assert edit.kind == kind and Edit.KINDS[kind] is type(edit)
    after = edit.run(GRAPHS)
    assert after.provenance is not None
    assert read_provenance(write_provenance(after.provenance), after)[1] == []
    assert after.provenance.binding(NodeRef()) is not None
    # At most the items the edit made are new; every other item keeps its receipt.
    unbound = [ref for ref in items(after) if after.provenance.binding(ref) is None]
    assert len(unbound) <= 2, unbound


@pytest.mark.parametrize("kind", sorted(EXAMPLES))
def test_every_kind_is_described(kind: str) -> None:
    assert EXAMPLES[kind](GRAPHS).describe()


def test_a_rename_carries_the_question_receipt() -> None:
    after = EXAMPLES["update-exam-question"](GRAPHS).run(GRAPHS)
    assert after.provenance is not None and after.provenance.binding(ExamRef("renamed"))


def _three() -> Node:
    blocks = (TextBlock("One.\n"), CalloutBlock("c", "Two.\n", "caveat"), TextBlock("Three.\n"))
    node = Node(
        id="n",
        title="N",
        claim="A claim.",
        region="biology",
        level=Level.FOUNDATIONS,
        minutes=5,
        blocks=blocks,
    )
    return attach(node, BlockRef(1), R, RECEIPT)


def test_receipts_follow_a_move() -> None:
    after = MoveBlock(at=1, to=0).run(_three())
    assert after.provenance is not None
    assert list(after.provenance.items) == [BlockRef(0)]


def test_merged_texts_keep_both_receipts() -> None:
    node = attach(_three(), BlockRef(2), "22345678-1234-4234-8234-123456789abc", RECEIPT)
    after = DeleteBlock(at=1).run(attach(node, BlockRef(0), R, RECEIPT))
    assert after.provenance is not None
    held = after.provenance.binding(BlockRef(0))
    assert held is not None and len(held.receipts) == 2


def test_accepted_binds_the_new_figure() -> None:
    added = AddFigure(at=0, caption="New.", text=_FIGURE.text)
    other = "32345678-1234-4234-8234-123456789abc"
    after = Accepted(edit=added, identity=other, receipt=RECEIPT, ref=None).run(GRAPHS)
    new = {f.stem for f in after.figures} - {f.stem for f in GRAPHS.figures}
    assert after.provenance is not None and len(new) == 1
    binding = after.provenance.binding(FigureRef(new.pop()))
    assert binding is not None and binding.baseline == other


def test_accepted_without_a_new_figure_is_refused() -> None:
    accepted = Accepted(edit=SetFields(title="T"), identity=R, receipt=RECEIPT, ref=None)
    with pytest.raises(EditError, match="exactly this figure"):
        accepted.run(GRAPHS)


def test_accepted_keeps_the_component() -> None:
    added = AddFigure(at=0, caption="New.", text=_FIGURE.text)
    accepted = Accepted(edit=added, identity=R, receipt=RECEIPT, ref=None, component="chart")
    with pytest.raises(EditError, match="component"):
        accepted.run(GRAPHS)


def test_an_image_record_carries_no_bytes() -> None:
    record = ImageRecord("x.png", "Alt.", "Ada", None, "CC0 1.0")
    assert AddImage(at=_IMAGE_AT, record=record, caption="X.\n").run(GRAPHS).images[-1] == record
