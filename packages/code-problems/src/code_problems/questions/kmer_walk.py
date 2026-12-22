"""`kmer-walk` (M8.6 spec, V2): the sequence a walk of k-mers spells."""

from code_problems.kit import Params
from code_problems.questions.kit import (
    Draw,
    QuestionKit,
    schema_of,
    span,
    span_rules,
    whole,
    within,
)
from code_problems.reads import kmers_of
from code_problems.rng import Rng

NAME = "kmer-walk"
ARROW = " → "
TRIES = 200


class KmerWalkQuestion(QuestionKit):
    name = NAME
    kind = "sequence"
    about = "A walk of k-mers; the answer is the sequence it spells."
    slots = ("walk", "k")
    needs = ("walk",)
    schema = schema_of(NAME)
    example = {"k": 3, "steps": [3, 5]}

    def rules(self, params: Params) -> list[tuple[str, str]]:
        return span_rules(params, "steps")

    def draw(self, params: Params, rng: Rng) -> Draw:
        k, steps = whole(params, "k"), within(rng, *span(params, "steps"))
        for _ in range(TRIES):
            spelled = rng.letters(k + steps - 1)
            walk = kmers_of(spelled, k)
            if len(set(walk)) == len(walk):  # a walk that revisits a k-mer reads two ways
                return Draw({"walk": ARROW.join(walk), "k": str(k)}, spelled)
        raise ValueError("no walk without a repeat")

    def proves(self, params: Params, drawn: Draw) -> str | None:
        walk = drawn.values["walk"].split(ARROW)
        spelled = walk[0]
        for before, after in zip(walk, walk[1:], strict=False):
            if before[1:] != after[:-1]:
                return f"{after} does not follow {before}"
            spelled += after[-1]
        return None if drawn.answer == spelled else f"the walk spells {spelled}, not {drawn.answer}"
