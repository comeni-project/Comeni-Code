"""`kmer-count` (M8.6 spec, V2): how many k-mers a read of a drawn length holds."""

from code_problems.kit import Params
from code_problems.questions.kit import Draw, QuestionKit, schema_of, span, span_rules, within
from code_problems.rng import Rng

NAME = "kmer-count"


class KmerCountQuestion(QuestionKit):
    name = NAME
    kind = "number"
    about = "A read's length and k; the answer is how many k-mers the read holds."
    slots = ("length", "k")
    needs = ("length", "k")
    schema = schema_of(NAME)
    example = {"length": [8, 20], "k": [3, 6]}

    def rules(self, params: Params) -> list[tuple[str, str]]:
        found = span_rules(params, "length", "k")
        if not found and span(params, "k")[1] >= span(params, "length")[0]:
            found.append(("params.k", "the largest must be smaller than the shortest length"))
        return found

    def draw(self, params: Params, rng: Rng) -> Draw:
        length, k = within(rng, *span(params, "length")), within(rng, *span(params, "k"))
        return Draw({"length": str(length), "k": str(k)}, length - k + 1)

    def proves(self, params: Params, drawn: Draw) -> str | None:
        length, k = int(drawn.values["length"]), int(drawn.values["k"])
        counted = sum(1 for at in range(length) if at + k <= length)
        return None if drawn.answer == counted else f"the answer is {counted}, not {drawn.answer}"
