"""Edits to a node as pure functions (M4.4 spec, M4W.3): `Node` in, `Node` out, no Django.

Each result is written with the canonical writer and read back with `parse_node_files`, the parse a
draft's save runs, so an edit is only as good as the files it makes. Nodes come from the fixtures.
"""

from dataclasses import replace

import pytest
from places import SALMON
from schema.content_helpers import reread as written_and_read

from code_schema import (
    ChoiceAnswer,
    ExamQuestion,
    Level,
    Link,
    Node,
    NumberAnswer,
    Option,
    Resource,
    TryQuestion,
    blocks_of,
    read_content,
)
from code_schema.blocks import CalloutBlock, SequenceBlock, TextBlock, TryBlock
from code_schema.edits import (
    AddExamQuestion,
    DeleteBlock,
    DeleteExamQuestion,
    EditError,
    InsertBlock,
    MoveBlock,
    SetFields,
    SetLinks,
    SetResources,
    UpdateBlock,
    UpdateExamQuestion,
)

CONTENT = read_content(SALMON)
DBG = CONTENT.nodes["de-bruijn-graphs"]
# Where kmers-per-read is asked: found, not counted, so a block added to the fixture moves nothing
# here (M6.6a added the domain figures and the green-path try).
ASKED = DBG.blocks.index(TryBlock(question="kmers-per-read"))
SHARED = DBG.blocks.index(TryBlock(question="shared-unitig"))
TPM = CONTENT.nodes["tpm"]

QUESTION = TryQuestion(
    id="edge-count",
    ask="How many edges does a 6-base read give a de Bruijn graph of 4-mers?",
    answer=NumberAnswer(value=3),
    hints=("Count the 4-mers in the read.",),
    rationale="A read of length L has L − k + 1 k-mers, and each is an edge.",
)
EXAM = ExamQuestion(
    id="tpm-share",
    title="If one transcript holds half the molecules in a sample, what is its TPM?",
    claim="",
    stem=blocks_of("If one transcript holds half the molecules in a sample, what is its TPM?\n"),
    answer=NumberAnswer(value=500000),
    level=None,
    rationale="TPM is a share of a million, so half the molecules is 500,000.",
)


def reread(node: Node) -> Node:
    return written_and_read(node, CONTENT)


def test_fields_change_and_nothing_else() -> None:
    edited = reread(SetFields(title="TPM, in short", level=Level.FOUNDATIONS).run(TPM))
    assert (edited.title, edited.level) == ("TPM, in short", Level.FOUNDATIONS)
    assert replace(edited, title=TPM.title, level=TPM.level) == TPM


def test_a_link_list_is_replaced() -> None:
    needs = (*TPM.needs, Link(node="probability", reason="TPM is a proportion of the sample."))
    assert reread(SetLinks(link_kind="needs", links=tuple(needs)).run(TPM)).needs == needs
    assert reread(SetLinks(link_kind="needs", links=()).run(TPM)).needs == ()


def test_resources_are_replaced() -> None:
    resource = Resource(
        kind="reading",
        provider="openstax",
        url="https://openstax.org/books/biology-2e/pages/17-1",
        covers="How sequencing reads are counted per transcript.",
        licence="CC BY 4.0",
        display="link",
        level=Level.FOUNDATIONS,
    )
    assert reread(SetResources(resources=(resource,)).run(TPM)).resources == (resource,)


def test_a_callout_is_inserted_between_blocks() -> None:
    callout = CalloutBlock(callout="caveat", title="Effective length", markdown="It is shorter.\n")
    edited = reread(InsertBlock(at=2, block=callout).run(DBG))
    assert edited.blocks[2] == callout
    assert len(edited.blocks) == len(DBG.blocks) + 1


def test_a_try_block_carries_its_question_in() -> None:
    edited = reread(
        InsertBlock(at=ASKED + 1, block=TryBlock(question="edge-count"), question=QUESTION).run(DBG)
    )
    assert [question.id for question in edited.questions] == [
        "kmers-per-read",
        "edge-count",
        "shared-unitig",
        "spell-the-path",
        "green-path",
        "trace-the-path",
        "assembly-order",
    ]


def test_a_try_block_without_its_question_is_an_edit_error() -> None:
    with pytest.raises(EditError, match="edge-count"):
        InsertBlock(at=2, block=TryBlock(question="edge-count")).run(DBG)


def test_a_question_id_already_asked_is_an_edit_error() -> None:
    with pytest.raises(EditError, match="kmers-per-read"):
        InsertBlock(
            at=2,
            block=TryBlock(question="kmers-per-read"),
            question=replace(QUESTION, id="kmers-per-read"),
        ).run(DBG)


def test_deleting_a_try_block_deletes_its_question() -> None:
    edited = reread(DeleteBlock(at=ASKED).run(DBG))
    assert [question.id for question in edited.questions] == [
        "shared-unitig",
        "spell-the-path",
        "green-path",
        "trace-the-path",
        "assembly-order",
    ]
    assert TryBlock(question="kmers-per-read") not in edited.blocks


def test_texts_brought_together_merge() -> None:
    # Deleting the try between two texts leaves one text block, as the body reads back.
    edited = reread(DeleteBlock(at=ASKED).run(DBG))
    assert not any(
        isinstance(a, TextBlock) and isinstance(b, TextBlock)
        for a, b in zip(edited.blocks, edited.blocks[1:], strict=False)
    )


def test_texts_brought_together_keep_a_paragraph_break() -> None:
    # #258: a text typed in the workbench ends its line but leaves no blank one; merged with the
    # text after it, the two stay paragraphs, never one run-on paragraph.
    typed = UpdateBlock(at=0, block=TextBlock(markdown="First paragraph.\n")).run(DBG)
    edited = reread(InsertBlock(at=1, block=TextBlock(markdown="Second paragraph.\n")).run(typed))
    assert edited.blocks[0] == TextBlock(markdown="First paragraph.\n\nSecond paragraph.\n")


def test_texts_already_apart_gain_no_second_blank_line() -> None:
    edited = reread(InsertBlock(at=1, block=TextBlock(markdown="A new paragraph.\n")).run(DBG))
    first = DBG.blocks[0]
    assert isinstance(first, TextBlock)
    assert edited.blocks[0] == TextBlock(markdown=f"{first.markdown}A new paragraph.\n")


def test_a_try_question_is_updated_through_its_block() -> None:
    changed = replace(DBG.questions[0], ask="How many 4-mers does a 10-base read contain?")
    edited = reread(
        UpdateBlock(at=ASKED, block=TryBlock(question="kmers-per-read"), question=changed).run(DBG)
    )
    assert edited.questions[0].ask == "How many 4-mers does a 10-base read contain?"


def test_a_block_moves() -> None:
    edited = reread(MoveBlock(at=ASKED, to=SHARED).run(DBG))
    assert [block for block in edited.blocks if isinstance(block, TryBlock)] == [
        TryBlock(question="shared-unitig"),
        TryBlock(question="kmers-per-read"),
        TryBlock(question="spell-the-path"),
        TryBlock(question="green-path"),
        TryBlock(question="trace-the-path"),
        TryBlock(question="assembly-order"),
    ]


@pytest.mark.parametrize("at", [-1, 99])
def test_a_position_out_of_range_is_an_edit_error(at: int) -> None:
    with pytest.raises(EditError, match="position"):
        DeleteBlock(at=at).run(DBG)


def test_the_exam_pool_is_edited_a_question_at_a_time() -> None:
    added = reread(AddExamQuestion(question=EXAM).run(TPM))
    assert [question.id for question in added.exam][-1] == "tpm-share"
    choice = replace(
        EXAM,
        answer=ChoiceAnswer(
            options=(
                Option(text="500,000", right=True),
                Option(text="0.5", plain=True),
                Option(text="50", plain=True),
            )
        ),
    )
    updated = reread(UpdateExamQuestion(question_id="tpm-share", question=choice).run(added))
    assert updated.exam[-1].answer == choice.answer
    assert reread(DeleteExamQuestion(question_id="tpm-share").run(updated)).exam == TPM.exam


def test_an_unknown_exam_question_is_an_edit_error() -> None:
    with pytest.raises(EditError, match="nothing-like-it"):
        DeleteExamQuestion(question_id="nothing-like-it").run(TPM)


def test_edits_never_change_their_input() -> None:
    before = (DBG.body, DBG.questions)
    DeleteBlock(at=1).run(DBG)
    InsertBlock(at=0, block=TextBlock(markdown="Lead.\n\n")).run(DBG)
    assert (DBG.body, DBG.questions) == before


# #173: questions are found by id, and text blocks fit the body they join.


def _swapped() -> Node:
    """de Bruijn graphs with its try questions listed in the other order: still a valid node."""
    return replace(DBG, questions=tuple(reversed(DBG.questions)))


def test_updating_a_try_block_finds_its_question_by_id() -> None:
    node = reread(_swapped())
    changed = replace(DBG.questions[0], ask="How many 4-mers does a 10-base read contain?")
    edited = reread(
        UpdateBlock(at=ASKED, block=TryBlock(question="kmers-per-read"), question=changed).run(node)
    )
    by_id = {question.id: question for question in edited.questions}
    assert by_id["kmers-per-read"].ask == changed.ask
    assert by_id["shared-unitig"] == DBG.questions[1]


def test_moving_a_block_leaves_the_questions_list_alone() -> None:
    node = reread(_swapped())
    assert reread(MoveBlock(at=0, to=1).run(node)).questions == node.questions


@pytest.mark.parametrize(
    "block",
    [
        TextBlock(markdown="No newline at the end"),
        CalloutBlock(callout="caveat", title="T", markdown="No end"),
    ],
)
def test_a_block_must_end_its_line(block: TextBlock | CalloutBlock) -> None:
    with pytest.raises(EditError, match="newline"):
        InsertBlock(at=0, block=block).run(DBG)


def test_a_block_uses_the_bodys_line_endings() -> None:
    crlf = replace(DBG, blocks=blocks_of(DBG.body.replace("\n", "\r\n")))
    with pytest.raises(EditError, match="line endings"):
        InsertBlock(at=0, block=TextBlock(markdown="Lead.\n\n")).run(crlf)
    edited = reread(InsertBlock(at=0, block=TextBlock(markdown="Lead.\r\n\r\n")).run(crlf))
    assert edited.body.startswith("Lead.\r\n\r\nA sequencer returns")
    assert "\n" not in edited.body.replace("\r\n", "")


@pytest.mark.parametrize(
    "block",
    [
        CalloutBlock(callout="caveat", title="a\nb", markdown="Text.\n"),
        CalloutBlock(callout="caveat", title="T", markdown="One.\n:::\nTwo.\n"),
    ],
)
def test_blocks_that_would_read_back_otherwise_are_refused(block: CalloutBlock) -> None:
    # #174: an edit stores what was sent, or nothing.
    from code_schema.edits import Unfaithful

    with pytest.raises(Unfaithful):
        InsertBlock(at=2, block=block).run(DBG)


def test_a_sequence_block_is_inserted() -> None:
    edited = reread(InsertBlock(at=1, block=SequenceBlock(letters="ACGTTGCA\n")).run(DBG))
    assert SequenceBlock(letters="ACGTTGCA\n") in edited.blocks
