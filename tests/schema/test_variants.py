"""A varied exam question (M8.6 spec): read, written back, refused by name, and drawn from a seed
into an ordinary question."""

import pytest
from altered import altered
from places import SALMON

from code_figures import figure_findings
from code_schema import read_content
from code_schema.answers import ChoiceAnswer, NumberAnswer, SequenceAnswer
from code_schema.diagnostics import diagnostic
from code_schema.exam import ExamQuestion, draw, parse_exam
from code_schema.variants import Varied
from code_schema.writer import write_exam_yaml

COUNT = """exam:
  - id: count-kmers
    title: How many k-mers does a read hold?
    kind: number
    stem: |
      How many {{k}}-mers does a read of {{length}} bases hold?
    variants:
      kit: kmer-count
      params:
        length:
          - 8
          - 20
        k:
          - 3
          - 6
    rationale: A read of length L holds L − k + 1 k-mers, so {{length}} − {{k}} + 1 = {{answer}}.
"""


def read(text: str) -> tuple[tuple[ExamQuestion, ...], list[str]]:
    questions, problems = parse_exam(text, file="exam.yaml", around=None)
    return questions, [
        f"{problem.code}:{problem.line} {problem.message}"
        for problem in problems
        if problem.code != "CS0813"
    ]


def only(text: str) -> ExamQuestion:
    (question,), said = read(text)
    assert said == []
    return question


def test_a_varied_question_reads_as_its_kit_and_params() -> None:
    question = only(COUNT)
    assert question.kind == "number"
    assert question.answer == Varied("kmer-count", {"length": [8, 20], "k": [3, 6]}, "number")


def test_a_pool_with_a_varied_question_writes_back_byte_for_byte() -> None:
    node = read_content(SALMON).nodes["de-bruijn-graphs"]
    folder = SALMON / "algorithms" / "de-bruijn-graphs"
    assert write_exam_yaml(node) == (folder / "exam.yaml").read_text(encoding="utf-8")
    assert sum(isinstance(question.answer, Varied) for question in node.exam) == 3


@pytest.mark.parametrize(
    ("before", "after", "said"),
    [
        (
            "kit: kmer-count",
            "kit: sudoku",
            'CS0826:8 "sudoku" is not a question kit (graph-artifact, kmer-count, kmer-walk)',
        ),
        (
            "kind: number",
            "kind: choice",
            "CS0826:8 kmer-count answers a number question, not a choice question",
        ),
        (
            "    rationale",
            "    answer: 8\n    rationale",
            "CS0826:16 count-kmers has variants and `answer`: its kit gives the answer",
        ),
        (
            "      kit: kmer-count\n",
            "",
            "CS0826:7 the variants of count-kmers are a kit and its params",
        ),
        (
            "bases hold?",
            "bases of {{size}} hold?",
            "CS0827:5 {{size}} is not a value of kmer-count (k, length)",
        ),
        (
            "bases hold?\n    variants",
            "bases hold? {{answer}}\n    variants",
            "CS0827:5 the stem of count-kmers holds {{answer}}, which gives it away",
        ),
        (
            "          - 20\n",
            "          - 2\n",
            "CS0828:9 params.length[1]: 2 is less than 4",
        ),
        (
            "          - 6\n",
            "          - 9\n",
            "CS0828:9 params.k: the largest must be smaller than the shortest length",
        ),
    ],
)
def test_what_is_wrong_is_refused_by_name(before: str, after: str, said: str) -> None:
    assert COUNT.count(before) == 1
    questions, found = read(COUNT.replace(before, after))
    assert (questions, found) == ((), [said])
    assert diagnostic(said.split(":")[0]).refuses


@pytest.mark.parametrize(
    ("stem", "said"),
    [
        ("How many 3-mers in 8 bases?", ["{{length}}", "{{k}}"]),
        ("How many {{k}}-mers in 8 bases?", ["{{length}}"]),
    ],
)
def test_a_stem_that_never_says_what_was_drawn_is_refused(stem: str, said: list[str]) -> None:
    """The final review's first finding: asked the same at every seed, answered differently."""
    written = "How many {{k}}-mers does a read of {{length}} bases hold?"
    assert read(COUNT.replace(written, stem)) == (
        (),
        [f"CS0827:5 the stem of count-kmers never says {slot}" for slot in said],
    )


def test_a_slot_left_in_a_written_question_is_a_warning() -> None:
    plain = COUNT[: COUNT.index("    variants")] + "    answer: 3\n    rationale: So.\n"
    (question,), said = read(plain)
    assert isinstance(question.answer, NumberAnswer)
    assert said == [
        "CS0831:5 count-kmers says {{k}} and does not vary: a learner reads it as written",
        "CS0831:5 count-kmers says {{length}} and does not vary: a learner reads it as written",
    ]
    assert not diagnostic("CS0831").refuses
    assert read(plain.replace("{{k}}", "{{x}}").replace("{{length}}", "9"))[1] == []


def test_ranges_too_narrow_to_vary_are_refused() -> None:
    narrow = COUNT.replace("          - 20\n", "          - 8\n").replace("- 6\n", "- 3\n")
    said = "params: seeds 0–19 give 1 different question; at least 12 are needed"
    assert read(narrow) == ((), [f"CS0830:9 {said}"])


def test_a_seed_that_goes_wrong_is_refused_and_named(monkeypatch: pytest.MonkeyPatch) -> None:

    from code_problems.questions import QUESTION_KITS

    from code_schema import variants

    kit = altered(QUESTION_KITS["kmer-count"], proves=lambda params, draw: "it is 3")
    monkeypatch.setattr(variants, "QUESTION_KITS", {"kmer-count": kit})
    variants.forget()
    assert read(COUNT) == ((), ["CS0829:8 kit: seed 0: it is 3"])
    variants.forget()


TEX = "In $G_{k}$ with $k = {{k}}$ and $L_{{{length}}}$, how many?"


def test_tex_is_left_alone_and_a_slot_inside_it_is_filled() -> None:
    stem = "How many {{k}}-mers does a read of {{length}} bases hold?"
    question = only(
        COUNT.replace(stem, "In $G_{k}$ with $k = {{k}}$ and $L_{{{length}}}$, how many?")
    )
    drawn = draw(question, 1).question
    values = only(COUNT.replace(stem, "{{k}} {{length}}"))
    k, length = draw(values, 1).question.stem_text.split()
    assert drawn.stem_text.strip() == f"In $G_{{k}}$ with $k = {k}$ and $L_{{{length}}}$, how many?"


def test_braces_mean_nothing_without_variants() -> None:
    stem = "Why is $x_{{y}}$ written so?"
    written = "How many {{k}}-mers does a read of {{length}} bases hold?"
    plain = COUNT[: COUNT.index("    variants")] + "    answer: 3\n    rationale: So.\n"
    question = only(plain.replace(written, stem))
    assert stem in question.stem_text
    assert draw(question, 4).question is question
    assert draw(question, 4).figures == ()


def test_a_drawn_question_is_an_ordinary_one() -> None:
    question = only(COUNT)
    one, again, other = (draw(question, seed).question for seed in (1, 1, 2))
    assert one == again != other
    assert isinstance(one.answer, NumberAnswer)
    assert one.rationale.endswith(f"= {one.answer.value}.")
    assert "{{" not in one.stem_text + one.rationale
    assert (one.id, one.title, one.kind) == (question.id, question.title, "number")


def test_the_de_bruijn_pool_passes_its_twenty_seeds_and_draws_its_figures() -> None:
    """The part's *done when*: the question with figure options, drawn and checked over 20 seeds."""
    content = read_content(SALMON)
    assert content.errors == ()
    pool = {question.id: question for question in content.nodes["de-bruijn-graphs"].exam}
    for seed in range(20):
        drawn = draw(pool["which-graph"], seed)
        assert isinstance(drawn.question.answer, ChoiceAnswer)
        options = drawn.question.answer.options
        assert [option.figure for option in options] == [f"which-graph--{n}" for n in (1, 2, 3, 4)]
        assert [option.figure for option in options] == [figure.stem for figure in drawn.figures]
        assert sum(option.right for option in options) == 1
        assert all(option.plain != option.right for option in options)
        for figure in drawn.figures:
            assert figure_findings(figure.component, figure.data) == []
            assert figure.alt and figure.text
        walk = draw(pool["spell-a-walk"], seed).question
        assert isinstance(walk.answer, SequenceAnswer)
        assert walk.answer.value in walk.rationale


def test_a_params_key_that_is_not_a_word_is_refused_never_raised() -> None:
    """#597 part 1's review: a number among the params' keys crashed the cached check."""
    text = COUNT.replace("        k:\n", "        1: 2\n        k:\n")
    _, said = read(text)
    assert any(line.startswith("CS0828") for line in said), said
