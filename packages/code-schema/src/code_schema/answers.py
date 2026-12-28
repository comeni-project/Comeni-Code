"""How a question is answered (spec M3P1.3, M4Q.3): one class per kind of answer.

`Answer` says what every kind must do: be read from a question's YAML and written back, and score
what someone gave. A question holds one, whichever pool it is in (spec M4E.2), and nobody else asks
which kind it is. A question whose answer a kit draws holds a `Varied` (`variants.py`) until then.

The browser grades by the same rules (`apps/web/src/body/grading.ts`), held to these by
`tests/fixtures/grading-cases.json`, which both suites run.
"""

import re
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from functools import reduce
from operator import or_
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Self, TypeGuard

from code_problems import Draw

from code_figures import derived
from code_schema.fields import Wrong, one_line, shown
from code_schema.figures import FigureFile, starter_text, stem_ok
from code_schema.records import Entry, Field

OPTIONS = (2, 5)
EXAM_OPTIONS = 3  # an exam's choice offers three to five (M4Q.3)
STEPS = (3, 8)
SLACK = 1e-9  # the web's: 0.4 - 0.3 is not 0.1 in floats

_option = one_line(max_len=120)
_unit = one_line(max_len=20)
_step = one_line(max_len=120)
_accepted = one_line(max_len=200)

# A number gives the answer away only when it stands alone: "5-mers" is not the answer 5.
_NOT_A_BOUNDARY = re.compile(r"[0-9A-Za-z.\-]")
# What JavaScript calls white space, so both graders trim alike: Python's own adds four control
# characters and leaves out the byte-order mark (#563).
_SPACES = "\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
_SPACE = re.compile(f"[{_SPACES}]+")
_ENDS = re.compile(f"^[{_SPACES}]+|[{_SPACES}]+$")


class NotAnAnswer(ValueError):
    """What was given cannot answer this question; its message is a sentence."""


@dataclass(frozen=True)
class OptionRules:
    """What a pool's options may hold, and how an unknown key in one is reported (spec M4E.3)."""

    keys: tuple[str, ...]
    code: str
    noun: str
    both: str  # an option with text and a figure (M6FA.3)
    minimum: int = 2  # how few options a choice may offer


TRY_OPTIONS = OptionRules(
    keys=("text", "figure", "right"), code="CS0324", noun="an option", both="CS0339"
)


@dataclass(frozen=True)
class Rule:
    """One check the exam builder lists (M4.8d spec, M4P.4): broken by any of its codes."""

    says: str
    codes: frozenset[str]


class NeedsItsFigure(ValueError):
    """A figure question that does not show the one figure it is answered by."""


@dataclass(frozen=True)
class Answer(ABC):
    """What a question is answered by, and how right something given is. Each kind decides what
    its kind decides — its rules, its place, its drawing, what it hides — and nobody else asks
    which kind it is (part 2 of the second audit)."""

    KINDS: ClassVar[dict[str, type[Answer]]] = {}  # every kind, as each is defined

    keys: ClassVar[tuple[str, ...]] = ()  # the fields of a question that hold it
    says: ClassVar[str]  # "a choice is answered by …"
    # A field of another kind is CS0337; M3 pinned a code and a sentence for some.
    foreign: ClassVar[dict[str, Wrong]] = {}

    # The exam builder's checks for its kind, beside those every question has (M4P.4).
    rules: ClassVar[tuple[Rule, ...]] = ()
    # Whether a kit's draw of it reads as text in a rationale: a choice's is an option.
    told: ClassVar[bool] = True

    kind: str = field(kw_only=True)

    def __init_subclass__(cls, written_as_kind: bool = True, **rest: Any) -> None:
        super().__init_subclass__(**rest)
        kind = cls.__dict__.get("kind")
        if kind is not None and written_as_kind:
            Answer.KINDS[kind if isinstance(kind, str) else kind.default] = cls

    @classmethod
    @abstractmethod
    def read(cls, entry: Entry, name: str, rules: OptionRules) -> Self | None:
        """The answer the question `name` writes; None, with its problems on `entry`, when it
        cannot be read."""

    @property
    @abstractmethod
    def written(self) -> dict[str, object]:
        """Its fields as a question writes them, in the spec's order; nothing empty."""

    @abstractmethod
    def score(self, given: object) -> float:
        """How right `given` is, from 0 to 1: only an order scores between (M4Q.3). Raises
        NotAnAnswer for what cannot answer it."""

    @property
    def asks(self) -> str:
        """The kind of question it makes: what a file's `kind:` says."""
        return self.kind

    def is_right(self, given: object) -> bool:
        """Right only when wholly right: a partly ordered answer is not (M4Q.3)."""
        return self.score(given) == 1.0

    def given_away_by(self, hint: str) -> bool:
        return False

    @property
    def option_figures(self) -> list[str]:
        """The stems of its options that are figures, in order (M6FA.3)."""
        return []

    def placed(self, figures: Sequence[str]) -> Self:
        """As its question places it, given the figures the question shows (a try's own; an exam
        stem's): itself, but for a figure answer, which names the one (M6FA.3)."""
        return self

    @property
    def answered_by(self) -> str | None:
        """The figure it is answered by, if it is answered by one."""
        return None

    def computed(self, accept: tuple[tuple[str, ...], ...]) -> Self:
        """With the selections its figure's task computes: itself, but for a figure answer."""
        return self

    def checked_in_exam(
        self,
        entry: Entry,
        name: str,
        written: dict[object, object],
        misconceptions: frozenset[str] | None,
    ) -> None:
        """What an exam asks more of its kind (M4Q.3); nothing for most."""
        return

    @classmethod
    def drawn(cls, made: Draw, name: str) -> tuple[Self, tuple[FigureFile, ...]]:
        """The answer a question kit's draw makes, with the figures its options are (M8.6)."""
        raise NotAnAnswer(f"no kit draws {cls.__name__}")

    @abstractmethod
    def hidden(self) -> Self:
        """Itself with its key blanked, its shape kept: what a reviewer is asked before answering
        (spec K3)."""


def answer_keys() -> tuple[str, ...]:
    """Every field that answers a question of some kind, in the order the files write them."""
    return tuple(dict.fromkeys(key for kind in Answer.KINDS.values() for key in kind.keys))


def _refusals(field: Field) -> int:
    """How many problems so far refuse; a warning never makes an answer unreadable (M4E.4)."""
    return sum(problem.refuses for problem in field.problems)


def read_answer(entry: Entry, name: str, *, rules: OptionRules = TRY_OPTIONS) -> Answer | None:
    """A question's answer, by its `kind`, which `read_head` has checked.

    Shared by every pool, so its rules and messages read the same wherever a question is asked.
    None when the answer itself is wrong. An answer that reads cleanly is returned even when another
    field is wrong, so the pool's own checks on it still run in the same pass (#149); a caller keeps
    a question only when the entry is sound.
    """
    kind = Answer.KINDS[str(entry.mapping["kind"])]
    before = _refusals(entry.field)
    others = set(answer_keys()) - set(kind.keys)
    for key in [str(key) for key in entry.mapping if key in others]:
        said = kind.foreign.get(key) or Wrong(
            "CS0337", f"the {{kind}} question {{name}} has `{key}` — it is answered by {kind.says}"
        )
        message = said.message.format(kind=entry.mapping["kind"], name=name)
        entry.problem(said.code, message, key=key)
    answer = kind.read(entry, name, rules)
    return None if _refusals(entry.field) > before else answer


@dataclass(frozen=True)
class Option:
    text: str  # "" for an option that is a figure
    right: bool = False
    # An exam option's link to a misconception callout by title (spec M4E.1); never on a try.
    misconception: str = ""
    # An exam option wrong on purpose, naming no misconception (M4.8c spec, M4Q.3).
    plain: bool = False
    figure: str | None = None  # a figure's stem, drawn as the option (M6.6b spec, M6FA.3)

    @property
    def said(self) -> str:
        """What tells it from the other options: its text, or its figure."""
        return self.text if self.figure is None else f"figure:{self.figure}"

    @property
    def written(self) -> dict[str, object]:
        written: dict[str, object] = (
            {"text": self.text} if self.figure is None else {"figure": self.figure}
        )
        if self.right:
            written["right"] = True
        if self.misconception:
            written["misconception"] = self.misconception
        if self.plain:
            written["plain"] = True
        return written

    @classmethod
    def read(cls, option: Entry, question: str, rules: OptionRules) -> Self | None:
        item = option.mapping
        option.unknown(
            rules.keys,
            rules.code,
            lambda key: f"unknown key `{key}` in {rules.noun} ({', '.join(rules.keys)})",
        )
        text, figure, right = item.get("text", ""), item.get("figure"), item.get("right", False)
        misconception, plain = item.get("misconception", ""), item.get("plain", False)
        if "text" in item and "figure" in item:
            option.problem(
                rules.both, f"an option of {question} has text and a figure — one or the other"
            )
            return None
        if "text" not in item and "figure" not in item:
            # At the field: an option has no line of its own until it has a key we know.
            option.field.problem("CS0325", f"an option of {question} has no text or figure")
            return None
        if "figure" in item and not stem_ok(figure):
            option.problem(
                "CS1022",
                f"{shown(figure)} is not a figure's name (lowercase words joined by hyphens)",
                key="figure",
            )
            return None
        if "text" in item and not option.check("text", _option, prefix=f"an option of {question} "):
            return None
        if not isinstance(right, bool):
            option.problem("CS0326", f"{shown(right)} is not true or false", key="right")
            return None
        if "misconception" in rules.keys and not option.check(
            "misconception", _option, prefix=f"a misconception in {question}: "
        ):
            return None
        if "plain" in rules.keys and not isinstance(plain, bool):
            option.problem("CS0822", f"{shown(plain)} is not true or false", key="plain")
            return None
        if not option.sound:
            return None
        return cls(
            text=str(text),
            right=right,
            misconception=str(misconception),
            plain=plain is True,
            figure=None if figure is None else str(figure),
        )


@dataclass(frozen=True)
class ChoiceAnswer(Answer):
    """Answered by picking one of its options; exactly one is right."""

    keys: ClassVar[tuple[str, ...]] = ("options",)
    says: ClassVar[str] = "picking one of its options"
    foreign: ClassVar[dict[str, Wrong]] = {
        "answer": Wrong(
            "CS0308",
            "the choice question {name} has an answer — a choice is answered by its options",
        ),
        "unit": Wrong("CS0313", "the choice question {name} has a unit"),
        "tolerance": Wrong("CS0314", "the choice question {name} has a tolerance"),
    }

    options: tuple[Option, ...]
    kind: Literal["choice"] = field(default="choice", kw_only=True)

    rules: ClassVar[tuple[Rule, ...]] = (
        Rule(
            "One right option of three to five",
            frozenset({"CS0309", "CS0327", "CS0328", "CS0329", "CS0335", "CS0818"}),
        ),
        Rule(
            "Each wrong option names a misconception or is plain",
            frozenset({"CS0809", "CS0810", "CS0819", "CS0820", "CS0821"}),
        ),
    )
    told: ClassVar[bool] = False

    @classmethod
    def drawn(cls, made: Draw, name: str) -> tuple[Self, tuple[FigureFile, ...]]:
        assert isinstance(made.answer, tuple)  # a choice kit draws options
        options: list[Option] = []
        figures: list[FigureFile] = []
        for at, option in enumerate(made.answer, start=1):
            stem = None
            if (figure := option.figure) is not None:
                # Two hyphens, which no figure's file can have, so a drawn one never hides one.
                stem = f"{name}--{at}"
                text = starter_text(figure.component, figure.alt, figure.data)
                # Drawn, not read: its derived values are worked out here, once.
                computed = derived(figure.component, figure.data)
                figures.append(
                    FigureFile(
                        stem, text, figure.component, figure.alt, figure.data, derived=computed
                    )
                )
            options.append(Option(option.text, option.right, plain=not option.right, figure=stem))
        return cls(tuple(options)), tuple(figures)

    def hidden(self) -> Self:
        blank = tuple(replace(o, right=False, misconception="", plain=False) for o in self.options)
        return replace(self, options=blank)

    def checked_in_exam(
        self,
        entry: Entry,
        name: str,
        written: dict[object, object],
        misconceptions: frozenset[str] | None,
    ) -> None:
        """An exam's choice: three options at least, and each wrong one names a misconception or
        says it is plain on purpose (M4Q.3); a forgotten one is a warning, a contradiction a
        refusal."""
        lines = entry.field.lines
        if len(self.options) < EXAM_OPTIONS:
            entry.problem(
                "CS0818",
                f"the exam question {name} has {len(self.options)} options "
                f"(an exam's choice offers {EXAM_OPTIONS} to 5)",
                key="options",
            )
        written_options = written["options"]
        assert isinstance(written_options, list)  # a sound choice wrote a list of mappings
        for item, option in zip(written_options, self.options, strict=True):
            if option.plain and option.misconception:
                entry.problem(
                    "CS0819",
                    f"an option of {name} names a misconception and says plain — one or the other",
                    line=lines.of(item, "plain"),
                )
            elif option.plain and option.right:
                entry.problem(
                    "CS0820", f"the right option of {name} says plain", line=lines.of(item, "plain")
                )
            elif option.misconception and option.right:
                entry.problem(
                    "CS0810",
                    f"the right option of {name} names a misconception — only a wrong option can",
                    line=lines.of(item, "misconception"),
                )
            elif (
                option.misconception
                and misconceptions is not None
                and option.misconception not in misconceptions
            ):
                entry.problem(
                    "CS0809",
                    f"`{option.misconception}` names no misconception callout in body.md",
                    line=lines.of(item, "misconception"),
                )
            elif not option.right and not option.plain and not option.misconception:
                entry.flag(
                    "CS0821",
                    f"`{option.text}` in {name} names no misconception "
                    "— name one, or write plain: true",
                )

    @classmethod
    def read(cls, entry: Entry, name: str, rules: OptionRules) -> Self | None:
        if not entry.require("options", "CS0309", f"the choice question {name} has no options"):
            return None
        options = _options(entry, name, rules)
        if options is None:
            entry.sound = False
            return None
        return cls(options=options)

    @property
    def written(self) -> dict[str, object]:
        return {"options": [option.written for option in self.options]}

    def score(self, given: object) -> float:
        """An option is given as its index, so the web may move its words."""
        if isinstance(given, bool) or not isinstance(given, int):
            raise NotAnAnswer("a choice is answered with an option's index")
        if not 0 <= given < len(self.options):
            raise NotAnAnswer(f"there is no option {given} (0 to {len(self.options) - 1})")
        return 1.0 if self.options[given].right else 0.0

    def given_away_by(self, hint: str) -> bool:
        right = next((option.text for option in self.options if option.right), "")
        return bool(right) and right.casefold() in hint.casefold()

    @property
    def option_figures(self) -> list[str]:
        return [option.figure for option in self.options if option.figure is not None]


def _options(entry: Entry, question: str, rules: OptionRules) -> tuple[Option, ...] | None:
    """A choice's options; None, with what is wrong, unless every one is sound and one is right.

    Not through `Field.entries`, because no options is the count's problem here, not an empty
    field's.
    """
    written, at = entry.mapping["options"], entry.field
    if not isinstance(written, list):
        at.problem("CS0322", f"the options of {question} must be a list")
        return None
    read: list[Option | None] = []
    for item in written:
        if isinstance(item, dict):
            read.append(Option.read(Entry(item, at), question, rules))
            continue
        at.problem(
            "CS0323", f"{shown(item)} is not an option — write text: and, on the right one, right:"
        )
        read.append(None)
    options = tuple(option for option in read if option is not None)
    if len(options) < len(read):
        return None
    if (wrong := _choice_problem(options, question, rules)) is not None:
        at.problem(wrong.code, wrong.message)
        return None
    return options


def _choice_problem(options: Sequence[Option], question: str, rules: OptionRules) -> Wrong | None:
    count = len(options)
    if not rules.minimum <= count <= OPTIONS[1]:
        word = "option" if count == 1 else "options"
        return Wrong(
            "CS0327", f"the question {question} has {count} {word} (a choice offers 2 to 5)"
        )
    right = sum(option.right for option in options)
    if right == 0:
        return Wrong("CS0328", f"the question {question} has no right option")
    if right > 1:
        word = "two" if right == 2 else str(right)
        return Wrong("CS0329", f"the question {question} has {word} right options")
    if _same([option.said for option in options]):
        return Wrong("CS0335", f"two options of {question} say the same thing")
    return None


@dataclass(frozen=True)
class NumberAnswer(Answer):
    """Answered with a value, right within its tolerance; none means exactly."""

    keys: ClassVar[tuple[str, ...]] = ("answer", "unit", "tolerance")
    says: ClassVar[str] = "a value, with its unit and tolerance"
    foreign: ClassVar[dict[str, Wrong]] = {
        "options": Wrong(
            "CS0310",
            "the number question {name} has options — a number question is answered with a value",
        )
    }

    value: float | int
    unit: str = ""
    tolerance: float | int | None = None
    kind: Literal["number"] = field(default="number", kw_only=True)

    rules: ClassVar[tuple[Rule, ...]] = (
        Rule("A number, with a sound tolerance", frozenset({"CS0311", "CS0312", "CS0315"})),
    )

    @classmethod
    def drawn(cls, made: Draw, name: str) -> tuple[Self, tuple[FigureFile, ...]]:
        assert isinstance(made.answer, int)  # a number kit draws a count
        return cls(made.answer), ()

    def hidden(self) -> Self:
        return replace(self, value=0, tolerance=None)

    @classmethod
    def read(cls, entry: Entry, name: str, rules: OptionRules) -> Self | None:
        written = entry.mapping
        value: float | int | None = None
        if entry.require("answer", "CS0311", f"the number question {name} has no answer"):
            if _is_number(given := written["answer"]):
                value = given
            else:
                entry.problem("CS0312", f"the answer of {name} is not a number", key="answer")
        if "unit" in written:
            entry.check("unit", _unit, prefix=f"the unit of {name} ")
        tolerance = written.get("tolerance")
        if "tolerance" in written and (not _is_number(tolerance) or tolerance < 0):
            entry.problem(
                "CS0315", f"the tolerance of {name} is not a number of 0 or more", key="tolerance"
            )
        if value is None:
            return None
        return cls(
            value=value,
            unit=str(written.get("unit", "")),
            tolerance=tolerance if _is_number(tolerance) else None,
        )

    @property
    def written(self) -> dict[str, object]:
        written: dict[str, object] = {"answer": self.value}
        if self.unit:
            written["unit"] = self.unit
        if self.tolerance is not None:
            written["tolerance"] = self.tolerance
        return written

    def score(self, given: object) -> float:
        if not _is_number(given):
            raise NotAnAnswer("a number question is answered with a finite number")
        return 1.0 if abs(given - self.value) <= (self.tolerance or 0) + SLACK else 0.0

    def given_away_by(self, hint: str) -> bool:
        low, needle = hint.casefold(), str(self.value).casefold()
        start = low.find(needle)
        while start != -1:
            before = low[start - 1] if start else " "
            after = low[start + len(needle) :][:1] or " "
            if not _NOT_A_BOUNDARY.match(before) and not _NOT_A_BOUNDARY.match(after):
                return True
            start = low.find(needle, start + 1)
        return False


@dataclass(frozen=True)
class SequenceAnswer(Answer):
    """Answered by typing: case and spaces ignored unless `exact`; any accepted form is right."""

    keys: ClassVar[tuple[str, ...]] = ("answer", "accept", "exact")
    says: ClassVar[str] = "typed text, with what else it accepts"

    value: str
    accept: tuple[str, ...] = ()
    exact: bool = False
    kind: Literal["sequence"] = field(default="sequence", kw_only=True)

    rules: ClassVar[tuple[Rule, ...]] = (
        Rule(
            "An answer, and accepted answers as text",
            frozenset({"CS0330", "CS0331", "CS0332"}),
        ),
    )

    @classmethod
    def drawn(cls, made: Draw, name: str) -> tuple[Self, tuple[FigureFile, ...]]:
        assert isinstance(made.answer, str)  # a sequence kit draws a text
        return cls(made.answer), ()

    def hidden(self) -> Self:
        return replace(self, value="", accept=())

    @classmethod
    def read(cls, entry: Entry, name: str, rules: OptionRules) -> Self | None:
        written = entry.mapping
        given = written.get("answer")
        if not isinstance(given, str) or not given.strip():
            entry.problem("CS0330", f"the sequence question {name} has no answer", key="answer")
            return None
        entry.check("answer", _accepted, prefix=f"the answer of {name} ")
        accept = written.get("accept", [])
        if not isinstance(accept, list) or any(
            not isinstance(form, str) or not form.strip() for form in accept
        ):
            entry.problem(
                "CS0331", f"the accepted answers of {name} must be a list of text", key="accept"
            )
            return None
        exact = written.get("exact", False)
        if not isinstance(exact, bool):
            entry.problem("CS0332", f"{shown(exact)} is not true or false", key="exact")
            return None
        return cls(value=given, accept=tuple(accept), exact=exact)

    @property
    def written(self) -> dict[str, object]:
        written: dict[str, object] = {"answer": self.value}
        if self.accept:
            written["accept"] = list(self.accept)
        if self.exact:
            written["exact"] = True
        return written

    def score(self, given: object) -> float:
        if not isinstance(given, str):
            raise NotAnAnswer("a sequence question is answered with text")
        return 1.0 if self._key(given) in map(self._key, (self.value, *self.accept)) else 0.0

    def _key(self, text: str) -> str:
        return _ENDS.sub("", text) if self.exact else _SPACE.sub("", text).lower()

    def given_away_by(self, hint: str) -> bool:
        return "".join(self.value.split()).casefold() in "".join(hint.split()).casefold()


@dataclass(frozen=True)
class OrderAnswer(Answer):
    """Answered by putting the steps in order; written in the right one (M4.8c spec, M4Q.3)."""

    keys: ClassVar[tuple[str, ...]] = ("steps",)
    says: ClassVar[str] = "its steps in order"

    steps: tuple[str, ...]
    kind: Literal["order"] = field(default="order", kw_only=True)

    rules: ClassVar[tuple[Rule, ...]] = (
        Rule("Three to eight different steps", frozenset({"CS0333", "CS0334", "CS0336"})),
    )

    def hidden(self) -> Self:
        """Its steps, but in no order they are answered in: alphabetical."""
        return replace(self, steps=tuple(sorted(self.steps, key=str.casefold)))

    @classmethod
    def read(cls, entry: Entry, name: str, rules: OptionRules) -> Self | None:
        steps = entry.mapping.get("steps")
        if not isinstance(steps, list) or any(not isinstance(step, str) for step in steps):
            entry.problem(
                "CS0333", f"the order question {name} has no steps, one line each", key="steps"
            )
            return None
        if not STEPS[0] <= len(steps) <= STEPS[1]:
            entry.problem(
                "CS0334",
                f"the order question {name} has {len(steps)} steps (an order has 3 to 8)",
                key="steps",
            )
            return None
        for step in steps:
            if (wrong := _step(step)) is not None:
                entry.problem(wrong.code, f"a step of {name} {wrong.message}", key="steps")
                return None
        if _same(steps):
            entry.problem("CS0336", f"two steps of {name} say the same thing", key="steps")
            return None
        return cls(steps=tuple(steps))

    @property
    def written(self) -> dict[str, object]:
        return {"steps": list(self.steps)}

    def score(self, given: object) -> float:
        """The share of step pairs in order, given as the steps' texts in the learner's order."""
        if (
            not isinstance(given, list)
            or any(not isinstance(step, str) for step in given)
            or sorted(given) != sorted(self.steps)
        ):
            raise NotAnAnswer("an order is answered with every step, once each")
        place = {step: at for at, step in enumerate(given)}
        pairs = [(a, b) for at, a in enumerate(self.steps) for b in self.steps[at + 1 :]]
        return sum(place[a] < place[b] for a, b in pairs) / len(pairs)


@dataclass(frozen=True)
class FigureAnswer(Answer):
    """Answered by working its figure (M6.6b spec, M6FA.3): right when the k-mers picked, in
    order, are one of `accept`, which the figure's component computes and the folder's read fills.
    In a try `figure` is the question's own; in the exam pool, the one figure its stem places."""

    says: ClassVar[str] = "working its figure"

    figure: str
    # Computed, never written: two answers that name the same figure are the same answer, so a
    # save that re-reads its files compares what was sent (#174), not what the read worked out.
    accept: tuple[tuple[str, ...], ...] = field(default=(), compare=False)
    kind: Literal["figure"] = field(default="figure", kw_only=True)

    rules: ClassVar[tuple[Rule, ...]] = (
        Rule("One figure in the stem, with a task, answers it", frozenset({"CS0824"})),
    )

    @classmethod
    def read(cls, entry: Entry, name: str, rules: OptionRules) -> Self | None:
        return cls(figure="")  # placed by its question: `placed`

    def placed(self, figures: Sequence[str]) -> Self:
        if len(figures) != 1:
            raise NeedsItsFigure(f"answered by one figure, shown {len(figures)}")
        return self if self.figure == figures[0] else replace(self, figure=figures[0])

    @property
    def answered_by(self) -> str | None:
        return self.figure

    def computed(self, accept: tuple[tuple[str, ...], ...]) -> Self:
        return replace(self, accept=accept)

    def hidden(self) -> Self:
        return replace(self, accept=())

    @property
    def written(self) -> dict[str, object]:
        return {}  # a try names its figure, an exam stem places it

    def score(self, given: object) -> float:
        if not self.accept:
            raise NotAnAnswer("this figure question's figure has no answer computed")
        if not isinstance(given, list) or any(not isinstance(kmer, str) for kmer in given):
            raise NotAnAnswer("a figure question is answered with the k-mers picked, in order")
        return 1.0 if tuple(given) in self.accept else 0.0


def _same(texts: Sequence[str]) -> bool:
    """Whether two texts read the same, case and surrounding spaces aside."""
    seen = [text.strip().casefold() for text in texts]
    return len(set(seen)) < len(seen)


def _is_number(value: object) -> TypeGuard[int | float]:
    """A finite number a float can hold: YAML's .nan and .inf are floats (#173), and JSON allows an
    integer of 4,000 digits (#188)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    try:
        as_float = float(value)
    except OverflowError:
        return False
    return as_float == as_float and abs(as_float) != float("inf")  # NaN is unequal to itself


# The kinds as one type, for a schema that says which there are: read from the classes, so a new one
# needs nothing here. To a type checker it is text, as `Answer.kind` is.
if TYPE_CHECKING:
    AnswerKind = str
    AnyAnswer = Answer
else:
    type AnswerKind = Literal[tuple(Answer.KINDS)]
    AnyAnswer = reduce(or_, Answer.KINDS.values())
