"""Figure edits as pure functions (M6.4 spec, M6FG.5): added, set and removed, Node in, Node out.

Each result is written and read back as a draft's save reads it, so an edit is only as good as the
files it makes.
"""

from dataclasses import replace

import pytest
from places import SALMON
from schema.content_helpers import reread as written_and_read

from code_schema import Node, blocks_of, read_content
from code_schema.blocks import FigureBlock, TextBlock, TryBlock
from code_schema.edits import AddFigure, EditError, RemoveFigure, SetFigure

CONTENT = read_content(SALMON)
TPM = CONTENT.nodes["tpm"]
DBG = CONTENT.nodes["de-bruijn-graphs"]
TEXT = (
    "component: flow\n"
    "alt: Two boxes, reads then k-mers, joined by one arrow.\n"
    "data:\n"
    "  # the smallest flow\n"
    "  nodes:\n"
    "    - {id: reads, label: reads}\n"
    "    - {id: kmers, label: k-mers}\n"
    "  edges:\n"
    "    - {from: reads, to: kmers}\n"
)


def reread(node: Node) -> Node:
    return written_and_read(node, CONTENT)


def added() -> Node:
    return AddFigure(
        at=0, component="flow", alt="Two boxes and an arrow.", caption="Reads, then k-mers."
    ).run(TPM)


def test_adding_a_figure_writes_its_starter_and_places_it() -> None:
    node = reread(added())
    assert node.blocks[0] == FigureBlock("flow", "Reads, then k-mers.\n")
    (figure,) = [f for f in node.figures if f.stem == "flow"]
    assert (figure.stem, figure.component) == ("flow", "flow")
    assert figure.alt == "Two boxes and an arrow."
    assert figure.text.startswith("component: flow\nalt: Two boxes and an arrow.\ndata:\n")


def test_a_second_figure_of_a_component_gets_a_free_stem() -> None:
    twice = AddFigure(at=1, component="flow", alt="Another.", caption="Again.").run(added())
    # figures/ is read in file-name order, so flow-2.yaml comes before flow.yaml
    # In file-name order, as figures/ is read: flow-2.yaml sorts before flow.yaml.
    assert [figure.stem for figure in twice.figures] == ["flow-2", "flow", "two-transcripts"]
    assert reread(twice).figures == twice.figures


def test_adding_a_figure_from_its_text_keeps_it_as_written() -> None:
    """M6CO.2: the composer sends the whole file; its stem comes from the file's component."""
    node = reread(AddFigure(at=0, text=TEXT, caption="Reads, then k-mers.").run(TPM))
    assert node.blocks[0] == FigureBlock("flow", "Reads, then k-mers.\n")
    (figure,) = [f for f in node.figures if f.stem == "flow"]
    assert figure.text == TEXT


@pytest.mark.parametrize(
    "given",
    [
        {},
        {"component": "flow"},
        {"text": TEXT, "component": "flow", "alt": "Both."},
        {"text": TEXT, "alt": "Both."},
    ],
)
def test_adding_takes_the_text_or_a_component_and_alt(given: dict[str, str]) -> None:
    with pytest.raises(EditError, match="give the file's text, or a component and alt text"):
        AddFigure(
            at=0,
            caption="A caption.",
            component=given.get("component"),
            alt=given.get("alt"),
            text=given.get("text"),
        ).run(TPM)


def test_adding_a_text_that_would_not_validate_says_why() -> None:
    with pytest.raises(EditError) as refused:
        AddFigure(at=0, text=TEXT.replace("label: k-mers", "label: on"), caption="A caption.").run(
            TPM
        )
    assert [p.code for p in refused.value.problems] == ["CS1023"]


def test_setting_a_figure_keeps_its_text_as_written() -> None:
    node = reread(SetFigure(stem="flow", text=TEXT).run(added()))
    assert node.figures[0].text == TEXT  # the comment, the flow style, the order
    assert node.figures[0].data["nodes"] == [
        {"id": "reads", "label": "reads"},
        {"id": "kmers", "label": "k-mers"},
    ]


def test_a_figure_that_would_not_validate_is_refused_with_its_problems() -> None:
    linked = TEXT + "  href: x\n"
    with pytest.raises(EditError) as refused:
        SetFigure(stem="flow", text=linked).run(added())
    assert [(p.code, p.field, p.message) for p in refused.value.problems] == [
        ("CS1002", "data.href", "not allowed")
    ]
    with pytest.raises(EditError) as broken:
        SetFigure(stem="flow", text="component: [\n").run(added())
    assert [p.code for p in broken.value.problems] == ["CS1023"]


def test_setting_a_figure_nobody_added_is_an_edit_error() -> None:
    with pytest.raises(EditError):
        SetFigure(stem="nope", text=TEXT).run(TPM)


def test_remove_figure_everywhere() -> None:
    """Review Focus 3: placed in the body, a try question and an exam stem, removed whole."""
    dbg = AddFigure(
        at=0, component="flow", alt="Two boxes and an arrow.", caption="Reads, then k-mers."
    ).run(DBG)
    asked = replace(dbg.questions[0], figure="flow")
    dbg = reread(replace(dbg, questions=(asked, *dbg.questions[1:])))
    gone = reread(RemoveFigure(stem="flow").run(dbg))
    assert all(figure.stem != "flow" for figure in gone.figures)
    assert not any(isinstance(b, FigureBlock) and b.file == "flow" for b in gone.blocks)
    assert all(question.figure != "flow" for question in gone.questions)
    assert any(isinstance(block, TextBlock | TryBlock) for block in gone.blocks)

    stem = blocks_of(TPM.exam[0].stem_text + "\n:::{figure} flow\nThe flow again.\n:::\n")
    tpm = reread(replace(added(), exam=(replace(TPM.exam[0], stem=stem), *TPM.exam[1:])))
    gone = reread(RemoveFigure(stem="flow").run(tpm))
    assert all(figure.stem != "flow" for figure in gone.figures)
    assert not any(
        isinstance(b, FigureBlock) and b.file == "flow" for q in gone.exam for b in q.stem
    )


def test_a_figure_goes_with_its_last_placement() -> None:
    """Deleting the exam question whose stem places TPM's table leaves the table placed by nothing;
    it goes with it, so the save stays valid (CS1021 would refuse it otherwise)."""
    from code_schema.edits import DeleteExamQuestion, without_unplaced_figures

    gone = without_unplaced_figures(DeleteExamQuestion(question_id="tpm-of-a").run(TPM))
    assert [figure.stem for figure in gone.figures] == []
    reread(gone)
    kept = without_unplaced_figures(added())
    assert sorted(figure.stem for figure in kept.figures) == ["flow", "two-transcripts"]


def test_a_figure_that_is_a_stems_only_block_is_not_removed() -> None:
    """#377, decided A: the stem would be empty (CS0816), so the removal is refused up front,
    naming the question; the author edits or deletes it first."""
    from code_schema.edits import EditError

    alone = replace(TPM.exam[0], stem=blocks_of(":::{figure} flow\nThe flow alone.\n:::\n"))
    tpm = reread(replace(added(), exam=(alone, *TPM.exam[1:])))
    with pytest.raises(EditError, match=f"the exam question {alone.id}"):
        RemoveFigure(stem="flow").run(tpm)


# ── a figure made for a question (M6.6b spec, M6FA.7) ───────────────────────────────────────────

TRACE = (
    "component: kmer-graph\n"
    "alt: A de Bruijn graph of six 3-mers; one path spells ACGTTAG.\n"
    "data:\n"
    "  reads:\n"
    "    - {sequence: ACGTT}\n"
    "    - {sequence: CGTTA}\n"
    "    - {sequence: GTTAG}\n"
    "    - {sequence: CGTC}\n"
    "  k: 3\n"
    "  highlight: none\n"
    "interact: {task: trace, spells: ACGTTAG}\n"
)


def test_a_figure_made_for_a_try_question_answers_it() -> None:
    from code_schema.answers import FigureAnswer

    node = reread(AddFigure(at=None, caption="", text=TRACE, question="spell-the-path").run(DBG))
    asked = next(q for q in node.questions if q.id == "spell-the-path")
    assert (asked.kind, asked.figure) == ("figure", "kmer-graph")
    assert isinstance(asked.answer, FigureAnswer) and asked.answer.accept
    assert not any(isinstance(b, FigureBlock) and b.file == "kmer-graph" for b in node.blocks)


def test_a_figure_made_for_an_exam_question_is_its_stems_figure() -> None:
    from code_schema.answers import FigureAnswer

    asked = TPM.exam[0]
    node = reread(AddFigure(at=None, caption="", text=TRACE, question=asked.id).run(TPM))
    again = next(q for q in node.exam if q.id == asked.id)
    assert isinstance(again.answer, FigureAnswer) and again.answer.figure == "kmer-graph"
    assert [b.file for b in again.stem if isinstance(b, FigureBlock)] == ["kmer-graph"]


def test_a_figure_for_no_such_question_is_refused() -> None:
    with pytest.raises(EditError):
        AddFigure(at=None, caption="", text=TRACE, question="no-such-question").run(DBG)


def test_a_figure_for_an_exam_question_whose_stem_has_one_is_refused() -> None:
    """#414: an author's figure in the stem is not dropped without a word; it is asked to go."""
    from code_schema.edits import AddExamQuestion

    asked = replace(
        TPM.exam[0], stem=blocks_of(TPM.exam[0].stem_text + "\n:::{figure} flow\nA figure.\n:::\n")
    )
    node = AddExamQuestion(question=asked).run(remove_exam(TPM, asked.id))
    with pytest.raises(EditError, match="already places a figure"):
        AddFigure(at=None, caption="", text=TRACE, question=asked.id).run(node)


def remove_exam(node: Node, question_id: str) -> Node:
    return replace(node, exam=tuple(q for q in node.exam if q.id != question_id))


def test_a_new_figure_for_an_exam_question_replaces_the_one_it_was_answered_by() -> None:
    from code_schema.answers import FigureAnswer

    asked = TPM.exam[0]
    once = reread(AddFigure(at=None, caption="", text=TRACE, question=asked.id).run(TPM))
    # As a draft's save does: a figure goes with its last placement.
    from code_schema.edits import without_unplaced_figures

    twice = reread(
        without_unplaced_figures(
            AddFigure(at=None, caption="", text=TRACE, question=asked.id).run(once)
        )
    )
    again = next(q for q in twice.exam if q.id == asked.id)
    assert isinstance(again.answer, FigureAnswer) and again.answer.figure == "kmer-graph-2"
    assert [b.file for b in again.stem if isinstance(b, FigureBlock)] == ["kmer-graph-2"]
