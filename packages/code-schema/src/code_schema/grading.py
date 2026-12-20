"""Grading a given answer (M4.5 spec, M4R.4).

The web app's rule (`apps/web/src/node/grading.ts`) in Python, held to it by
`tests/fixtures/grading-cases.json`, which both suites run, so the server can grade a
reviewer's answers, and later a self-test, by the same rule a learner meets: a choice is right
at its right option; a number within its tolerance, none meaning exact, with a slack for floats.
A choice is given as an option's index, which the web may move to. A sequence is right in any of
its forms, case and spaces aside unless exact; an order scores the share of step pairs in order,
given as the step texts in the learner's order (M4.8c spec, M4Q.3). A figure answer is right when
the k-mers picked, in order, are one of the selections its figure computes (M6.6b spec, M6FA.3).
"""

from __future__ import annotations

import re

from code_schema.questions import (
    Answer,
    ChoiceAnswer,
    FigureAnswer,
    NumberAnswer,
    OrderAnswer,
    SequenceAnswer,
)

SLACK = 1e-9  # the web's: 0.4 - 0.3 is not 0.1 in floats


class NotAnAnswer(ValueError):
    """What was given cannot answer this question; its message is a sentence."""


def _is_number(given: object) -> bool:
    """A finite number a float can hold: JSON allows an integer of 4,000 digits (#188)."""
    if isinstance(given, bool) or not isinstance(given, int | float):
        return False
    try:
        as_float = float(given)
    except OverflowError:
        return False
    return as_float == as_float and abs(as_float) != float("inf")  # NaN is unequal to itself


# What JavaScript calls white space, so both graders trim alike: Python's own adds four control
# characters and leaves out the byte-order mark (#563).
_SPACES = "\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
_SPACE = re.compile(f"[{_SPACES}]+")
_ENDS = re.compile(f"^[{_SPACES}]+|[{_SPACES}]+$")


def _loose(text: str) -> str:
    return _SPACE.sub("", text).lower()


def _trimmed(text: str) -> str:
    return _ENDS.sub("", text)


def score(answer: Answer, given: object) -> float:
    """How right `given` is, from 0 to 1: only an order scores between (M4Q.3)."""
    match answer:
        case ChoiceAnswer(options=options):
            if isinstance(given, bool) or not isinstance(given, int):
                raise NotAnAnswer("a choice is answered with an option's index")
            if not 0 <= given < len(options):
                raise NotAnAnswer(f"there is no option {given} (0 to {len(options) - 1})")
            return 1.0 if options[given].right else 0.0
        case NumberAnswer(value=value, tolerance=tolerance):
            if not _is_number(given):
                raise NotAnAnswer("a number question is answered with a finite number")
            assert isinstance(given, int | float)
            return 1.0 if abs(given - value) <= (tolerance or 0) + SLACK else 0.0
        case SequenceAnswer(value=value, accept=accept, exact=exact):
            if not isinstance(given, str):
                raise NotAnAnswer("a sequence question is answered with text")
            key = _trimmed if exact else _loose
            return 1.0 if key(given) in {key(form) for form in (value, *accept)} else 0.0
        case OrderAnswer(steps=steps):
            if (
                not isinstance(given, list)
                or any(not isinstance(step, str) for step in given)
                or sorted(given) != sorted(steps)
            ):
                raise NotAnAnswer("an order is answered with every step, once each")
            place = {step: at for at, step in enumerate(given)}
            pairs = [(a, b) for at, a in enumerate(steps) for b in steps[at + 1 :]]
            return sum(place[a] < place[b] for a, b in pairs) / len(pairs)
        case FigureAnswer(accept=accept):
            # The k-mers picked, in order, right when one of the selections its figure computes.
            if not accept:
                raise NotAnAnswer("this figure question's figure has no answer computed")
            if not isinstance(given, list) or any(not isinstance(kmer, str) for kmer in given):
                raise NotAnAnswer("a figure question is answered with the k-mers picked, in order")
            return 1.0 if tuple(given) in accept else 0.0
    raise AssertionError(f"an answer of no known kind: {answer!r}")


def is_right(answer: Answer, given: object) -> bool:
    """Right only when wholly right: a partly ordered answer is not (M4Q.3)."""
    return score(answer, given) == 1.0
