"""A node's problem for its page (M6.8a spec, M6LP.2–M6LP.4): what the page shows, the version a
dataset is made from, a seed's dataset, and a learner's answer checked by the problem's kit.

The kit runs here, in the request; nothing about the learner is stored. The answer is never sent.
"""

import hashlib
import re

from code_problems import Case, Dataset, Rng, registry
from code_problems.kit import Kit

from code_api.content.models import NodeProblem
from code_api.content.schemas import AnswerOut, ProblemShownOut
from code_api.errors import DomainError
from code_schema.problem_file import ProblemFile, stored_problem

# A version per problem text and kit, within this process: a deploy restarts it (M6LP.2).
_VERSIONS: dict[tuple[str, int], str] = {}
_DIGITS = re.compile(r"[0-9]{1,20}")


class NotASeed(DomainError):
    code, status = "CA0011", 422
    says = "A seed is a whole number below 2**64, written in digits."


class NoProblem(DomainError):
    code, status = "CA0009", 404

    def __init__(self, node_id: str) -> None:
        super().__init__(f"{node_id} has no problem.")


class ProblemChanged(DomainError):
    code = "CA0010"
    says = (
        "This problem was updated after you downloaded your dataset. Download it again; "
        "your answer to the old one can't be checked."
    )


class AnswerTooLong(DomainError):
    code, status = "CA0012", 422
    says = "An answer can be at most 1 MB."


def stored(row: NodeProblem) -> ProblemFile:
    """The problem as the index stored it, with no self-test (#420)."""
    return stored_problem(row.text, row.sample_dataset, row.sample_output)


def _kit(problem: ProblemFile) -> Kit:
    return registry.KITS[problem.kit]


def callouts(problem: ProblemFile, named: tuple[str, ...] | None = None) -> list[str]:
    """The callout titles the file maps mistakes to, in the kit's order, each once; only those
    `named` mistakes when given."""
    titles: list[str] = []
    for mistake in _kit(problem).mistakes:
        if named is not None and mistake not in named:
            continue
        title = problem.mistakes.get(mistake)
        if title is not None and title not in titles:
            titles.append(title)
    return titles


def shown(problem: ProblemFile) -> ProblemShownOut:
    """What a page shows of a problem: never its params, its mistakes'
    names, its rationale or an answer."""
    return ProblemShownOut(
        title=problem.title,
        rung=problem.rung,
        statement=problem.statement,
        given=problem.given,
        returns=problem.returns,
        sample_dataset=problem.sample.dataset.text,
        sample_output=problem.sample.answer,
        hints=list(problem.hints),
        callouts=callouts(problem),
        kit=problem.kit,
        size=_kit(problem).cost(problem.params),
    )


def dataset(problem: ProblemFile, seed: int) -> Dataset:
    return _kit(problem).generate(problem.params, Rng(seed))


def version(problem: ProblemFile) -> str:
    """The text and the kit's own run at seed 0, hashed: a changed kit is a changed version."""
    kit = _kit(problem)
    key = (problem.text, id(kit))
    if key not in _VERSIONS:
        made = kit.generate(problem.params, Rng(0))
        answer = kit.solve(Case(problem.params, made, ""))
        whole = "\0".join((problem.text, made.text, answer))
        _VERSIONS[key] = hashlib.sha256(whole.encode()).hexdigest()[:12]
    return _VERSIONS[key]


def seed_of(text: str) -> int:
    """A seed as the page sends it: digits, below 2**64 (M6LP.1)."""
    if not _DIGITS.fullmatch(text) or int(text) >= 2**64:
        raise NotASeed()
    return int(text)


def verdict(problem: ProblemFile, seed: int, given: str) -> AnswerOut:
    """The kit's check of an answer to this seed's dataset: never the answer, the rationale only
    when right (M6LP.4). A byte-order mark a Windows editor wrote is dropped first."""
    kit = _kit(problem)
    made = dataset(problem, seed)
    answer = kit.solve(Case(problem.params, made, ""))
    found = kit.check(Case(problem.params, made, answer), given.removeprefix("\ufeff"))
    return AnswerOut(
        right=found.right,
        said=found.said,
        callouts=callouts(problem, found.mistakes),
        rationale=problem.rationale if found.right else None,
    )


def forget() -> None:
    """Drop the kept versions (a test that swaps a kit)."""
    _VERSIONS.clear()
