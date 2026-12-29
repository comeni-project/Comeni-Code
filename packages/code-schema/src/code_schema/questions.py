"""A node's try questions, as written in node.yaml (spec M3P1.3, tutor spec T6.2).

A try question is formative: it is asked inside the prose where the marker puts it, gives its
hints one at a time on request, and shows its rationale after either answer. Exam questions
(T7.1) are a different thing and are not these.

`kind` is written rather than inferred from which of options/answer is present, so a refusal can
name what is wrong.
"""

from __future__ import annotations

from dataclasses import dataclass

from code_schema.answers import Answer, AnyAnswer, NeedsItsFigure, answer_keys, read_answer
from code_schema.fields import one_line, one_of, one_sentence, shown, slug
from code_schema.figures import not_a_stem, stem_ok
from code_schema.problems import Problem
from code_schema.records import Entry, Field
from code_schema.yaml_lines import Lines

TRY_FIELD = "try"
MAX_HINTS = 3
_KEYS = ("id", "kind", "ask", "figure", *answer_keys(), "hints", "rationale")
_id = slug(noun="question id")
_kind = one_of(tuple(Answer.KINDS), noun="kind of question")
_ask = one_sentence(max_len=200)
_hint = one_sentence(max_len=200)
_rationale = one_line(max_len=400)


@dataclass(frozen=True)
class TryQuestion:
    """A question asked inside the prose, with hints. Exam questions are not these (M4E.2)."""

    id: str
    ask: str
    answer: AnyAnswer
    hints: tuple[str, ...]
    rationale: str
    figure: str | None = None  # a figure's stem, drawn above the ask (M6.4 spec, M6FG.1)

    @property
    def kind(self) -> str:
        return self.answer.asks

    @property
    def figures(self) -> list[str]:
        """The figures it shows, by stem: its own, and the options that are one."""
        own = [] if self.figure is None else [self.figure]
        return own + self.answer.option_figures

    @property
    def written(self) -> dict[str, object]:
        """The spec's field order (M3P1.3); nothing empty is invented."""
        written: dict[str, object] = {"id": self.id, "kind": self.kind, "ask": self.ask}
        if self.figure is not None:
            written["figure"] = self.figure
        written |= self.answer.written
        written["hints"] = list(self.hints)
        written["rationale"] = self.rationale
        return written


def read_head(entry: Entry, *, ask: bool = True) -> tuple[str, str] | None:
    """A question's id and kind, its ask checked; None when it cannot be named or checked further.

    Shared by every pool (spec M4E.3).
    """
    written = entry.mapping
    if not entry.require("id", "CS0304", "a question has no id") or not entry.check("id", _id):
        return None
    name = str(written["id"])
    entry.name = name
    kind = written.get("kind")
    if not entry.require(
        "kind", "CS0305", f"the question {name} has no kind ({', '.join(Answer.KINDS)})"
    ):
        return None
    if not entry.check("kind", _kind):
        return None
    if ask and entry.require("ask", "CS0307", f"the question {name} has no ask"):
        entry.check("ask", _ask, prefix=f"the question asked by {name} ")
    return name, str(kind)


def read_rationale(entry: Entry, name: str) -> str:
    rationale = entry.mapping.get("rationale", "")
    if entry.require("rationale", "CS0320", f"the question {name} has no rationale"):
        entry.check("rationale", _rationale, prefix=f"the rationale of {name} ")
    return str(rationale)


def repeated(entry: Entry, name: str, seen: set[str]) -> bool:
    """Whether `name` was already asked in this pool; the first time, it is remembered."""
    if name in seen:
        entry.problem("CS0321", f"{name} is asked twice in this node", key="id")
        return True
    seen.add(name)
    return False


def _read_hints(entry: Entry, name: str) -> tuple[str, ...]:
    """A question's hints, one at a time, when every one is sound."""
    if not entry.require("hints", "CS0316", f"the question {name} has no hints"):
        return ()
    given = entry.mapping["hints"]
    if not isinstance(given, list) or not given:
        entry.problem(
            "CS0317", f"the hints of {name} must be a list, one hint at a time", key="hints"
        )
        return ()
    if len(given) > MAX_HINTS:
        entry.problem(
            "CS0318",
            f"the question {name} has {len(given)} hints (at most {MAX_HINTS})",
            key="hints",
        )
        return ()
    wrong_hints = [_hint(hint) for hint in given]
    for found in wrong_hints:
        if found is not None:
            entry.problem(found.code, f"a hint for {name} {found.message}", key="hints")
    return () if any(wrong_hints) else tuple(str(hint) for hint in given)


def parse_questions(
    value: object, *, lines: Lines, file: str
) -> tuple[tuple[TryQuestion, ...], list[Problem]]:
    """One try: field. Never raises; returns the sound questions and every problem."""
    problems: list[Problem] = []
    field = Field(TRY_FIELD, lines=lines, file=file, problems=problems)
    questions: list[TryQuestion] = []
    seen: set[str] = set()

    for entry in field.entries(
        value,
        not_a_list=("CS0301", "must be a list of questions"),
        not_a_mapping=("CS0302", lambda item: f"{shown(item)} is not a question"),
    ):
        written = entry.mapping
        entry.unknown(
            _KEYS, "CS0303", lambda key: f"unknown key `{key}` in a question ({', '.join(_KEYS)})"
        )

        # A question with no sound id or kind cannot be named or checked further.
        if (head := read_head(entry)) is None:
            continue
        name, kind = head

        answer = read_answer(entry, name)

        hints = _read_hints(entry, name)
        rationale = read_rationale(entry, name)
        figure = written.get("figure")
        if "figure" in written and not stem_ok(figure):
            entry.problem(
                "CS1022",
                not_a_stem(figure),
                key="figure",
            )

        if answer is not None and entry.sound:
            try:
                answer = answer.placed([figure] if isinstance(figure, str) else [])
            except NeedsItsFigure:
                entry.problem(
                    "CS0338",
                    f"the figure question {name} has no figure — name the figure it is answered by",
                    key="kind",
                )

        if not entry.sound:
            continue
        assert answer is not None  # a sound entry has a sound answer
        question = TryQuestion(
            id=name,
            ask=str(written["ask"]),
            answer=answer,
            hints=hints,
            rationale=rationale,
            figure=None if figure is None else str(figure),
        )
        if any(answer.given_away_by(hint) for hint in hints):
            entry.problem("CS0319", f"a hint for {name} contains the answer", key="hints")
            continue
        if repeated(entry, name, seen):
            continue
        questions.append(question)
    return tuple(questions), problems
