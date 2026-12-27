"""An exam question drawn anew from a seed (M8.6 spec): its kit and params read and checked over
twenty seeds, and the question drawn as an ordinary one.

The author writes the words; `{{name}}` in the stem or the rationale is a value the kit draws, and
nothing else is evaluated. Braces mean nothing in a question without `variants`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import TYPE_CHECKING, Literal, Self

from code_problems import (
    QUESTION_KITS,
    Draw,
    QuestionKit,
    named,
    params_findings,
    question_self_test,
)

from code_figures import Finding
from code_schema.answers import (
    TRY_OPTIONS,
    Answer,
    ChoiceAnswer,
    NotAnAnswer,
    NumberAnswer,
    Option,
    OptionRules,
    SequenceAnswer,
    answer_keys,
)
from code_schema.body import blocks_of
from code_schema.fields import shown
from code_schema.figures import FigureFile, starter_text
from code_schema.records import Entry

if TYPE_CHECKING:
    from code_schema.exam import ExamQuestion

VARIANTS = "variants"
ANSWER = "answer"  # the slot every kit has besides its values, in a rationale only
_KEYS = {"kit", "params"}
_SLOT = re.compile(r"\{\{([^{}\n]*)\}\}")


def forget() -> None:
    """Drop the kept runs (tests that swap a kit)."""
    _checked_by.cache_clear()


class _Asked:
    """One check's question, kept as written (the params exactly as `draw` reads them) and known
    by their `repr`, which any params have (a key need not be a word)."""

    def __init__(self, kit: QuestionKit, params: Mapping[str, object], name: str) -> None:
        self.kit, self.params, self.name = kit, params, name
        self._key = (kit, repr(params), name)

    def __hash__(self) -> int:
        return hash(self._key)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _Asked) and self._key == other._key


def _checked(kit: QuestionKit, params: Mapping[str, object], name: str) -> tuple[Finding, ...]:
    return _checked_by(_Asked(kit, params, name))


@lru_cache(maxsize=256)
def _checked_by(asked: _Asked) -> tuple[Finding, ...]:
    """The check is deterministic: run once per kit, params and question (as a problem's is,
    M6PR.4), the latest few hundred kept (#594)."""
    kit, params, name = asked.kit, asked.params, asked.name
    return tuple(params_findings(kit, params) or question_self_test(kit, params, name))


@dataclass(frozen=True)
class Varied(Answer, written_as_kind=False):
    """An exam question whose values and answer a kit draws from a seed (M8.6 spec, V1). It takes
    an answer's place until `draw` gives the question its own, of the kind it `answers`."""

    kit: str
    params: Mapping[str, object]
    answers: str  # the kind of question its kit makes, which the file says too
    kind: Literal["varied"] = field(default="varied", kw_only=True)

    @classmethod
    def read(cls, entry: Entry, name: str, rules: OptionRules = TRY_OPTIONS) -> Self | None:
        """The question's `variants`, checked over twenty seeds."""
        given, kind = entry.mapping[VARIANTS], str(entry.mapping["kind"])
        for key in entry.mapping:
            if key in answer_keys():
                said = f"{name} has variants and `{key}`: its kit gives the answer"
                entry.problem("CS0826", said, key=str(key))
        if (
            not isinstance(given, dict)
            or set(given) != _KEYS
            or not isinstance(given["kit"], str)
            or not isinstance(given["params"], dict)
        ):
            said = f"the variants of {name} are a kit and its params"
            entry.problem("CS0826", said, key=VARIANTS)
            return None
        at = entry.field.lines.of
        kit = QUESTION_KITS.get(given["kit"])
        if kit is None:
            known = ", ".join(sorted(QUESTION_KITS))
            said = f"{shown(given['kit'])} is not a question kit ({known})"
            entry.problem("CS0826", said, line=at(given, "kit"))
            return None
        if kind != kit.kind:
            said = f"{kit.name} answers a {kit.kind} question, not a {kind} question"
            entry.problem("CS0826", said, line=at(given, "kit"))
            return None
        _slots(entry, name, kit)
        for finding in _checked(kit, given["params"], name):
            line = at(given, "kit" if finding.path == "kit" else "params")
            entry.problem(finding.code, f"{finding.path}: {finding.message}", line=line)
        return cls(kit.name, given["params"], kit.kind) if entry.sound else None

    @property
    def asks(self) -> str:
        return self.answers

    @property
    def written(self) -> dict[str, object]:
        return {VARIANTS: {"kit": self.kit, "params": dict(self.params)}}

    def score(self, given: object) -> float:
        raise NotAnAnswer("a question that varies is drawn before it is answered")


def _slots(entry: Entry, name: str, kit: QuestionKit) -> None:
    """Every `{{name}}` is a value the kit draws; the answer is one only in the rationale."""
    for key in ("stem", "rationale"):
        for slot in dict.fromkeys(_SLOT.findall(str(entry.mapping.get(key, "")))):
            if slot in kit.slots or (slot == ANSWER and key == "rationale" and _told(kit)):
                continue
            if slot == ANSWER and key == "stem":
                said = f"the stem of {name} holds {{{{{ANSWER}}}}}, which gives it away"
            else:
                known = ", ".join(sorted(kit.slots))
                said = f"{{{{{slot}}}}} is not a value of {kit.name} ({known})"
            entry.problem("CS0827", said, key=key)
    stem = str(entry.mapping.get("stem", ""))
    for slot in kit.needs:
        if f"{{{{{slot}}}}}" not in stem:
            said = f"the stem of {name} never says {{{{{slot}}}}}"
            entry.problem("CS0827", said, key="stem")


def flag_slots(entry: Entry, name: str) -> None:
    """A warning for a kit's value named by a question that does not vary: what is left when its
    author writes the answer instead, and what a learner would read."""
    known = {ANSWER} | {slot for kit in QUESTION_KITS.values() for slot in kit.slots}
    for key in ("stem", "rationale"):
        for slot in dict.fromkeys(_SLOT.findall(str(entry.mapping.get(key, "")))):
            if slot in known:
                said = (
                    f"{name} says {{{{{slot}}}}} and does not vary: a learner reads it as written"
                )
                entry.flag("CS0831", said, key=key)


def _told(kit: QuestionKit) -> bool:
    """Whether the answer reads as text: a choice's is an option, drawn in no fixed place."""
    return kit.kind != "choice"


@dataclass(frozen=True)
class Drawn:
    question: ExamQuestion
    figures: tuple[FigureFile, ...] = ()  # those its options are, which no folder holds


def draw(question: ExamQuestion, seed: int) -> Drawn:
    """The question with its values drawn from `seed`; one that does not vary, as it is."""
    varied = question.answer
    if not isinstance(varied, Varied):
        return Drawn(question)
    made = QUESTION_KITS[varied.kit].draw(varied.params, named(seed, question.id))
    answer, figures = _answer(made, question.id)
    values = dict(made.values)
    if not isinstance(made.answer, tuple):
        values[ANSWER] = str(made.answer)

    def filled(text: str) -> str:
        return _SLOT.sub(lambda found: values[found.group(1)], text)

    return Drawn(
        replace(
            question,
            stem=blocks_of(filled(question.stem_text)),
            rationale=filled(question.rationale),
            answer=answer,
        ),
        figures,
    )


def _answer(
    made: Draw, name: str
) -> tuple[ChoiceAnswer | NumberAnswer | SequenceAnswer, tuple[FigureFile, ...]]:
    if isinstance(made.answer, int):
        return NumberAnswer(made.answer), ()
    if isinstance(made.answer, str):
        return SequenceAnswer(made.answer), ()
    options: list[Option] = []
    figures: list[FigureFile] = []
    for at, option in enumerate(made.answer, start=1):
        stem = None
        if (figure := option.figure) is not None:
            # Two hyphens, which no figure's file can have, so a drawn one never hides one.
            stem = f"{name}--{at}"
            text = starter_text(figure.component, figure.alt, figure.data)
            figures.append(FigureFile(stem, text, figure.component, figure.alt, figure.data))
        options.append(Option(option.text, option.right, plain=not option.right, figure=stem))
    return ChoiceAnswer(tuple(options)), tuple(figures)
