"""The 20-seed check of a varied question (M8.6 spec, V3). Findings carry CS0828–CS0830, declared
in code-schema's registry."""

from code_figures.findings import Finding
from code_figures.registry import figure_findings
from code_figures.schema import validate
from code_problems.kit import Params
from code_problems.questions.kit import Draw, QuestionKit
from code_problems.rng import named

PARAMS = "CS0828"  # params outside the kit's schema or rules
SEED = "CS0829"  # a seed whose question is wrong
ALIKE = "CS0830"  # too few different questions
QUESTION_CODES = frozenset({PARAMS, SEED, ALIKE})
SEEDS = range(20)
DISTINCT = 12  # of 20: a small question draws from few values, and repeats some by chance


def params_findings(kit: QuestionKit, params: Params) -> list[Finding]:
    found = [Finding(PARAMS, f.path, f.message) for f in validate(kit.schema, params, "params")]
    return found or [Finding(PARAMS, where, message) for where, message in kit.rules(params)]


def _wrong(kit: QuestionKit, params: Params, drawn: Draw) -> str | None:
    if isinstance(drawn.answer, tuple):
        right = sum(option.right for option in drawn.answer)
        if right != 1:
            return f"has {right} right options"
        said = {repr((o.text, o.figure and o.figure.data)) for o in drawn.answer}
        if len(said) < len(drawn.answer):
            return "two options are alike"
        for option in drawn.answer:
            if option.figure is None:
                continue
            found = figure_findings(option.figure.component, option.figure.data)
            if found:
                return f"a figure's {found[0].path}: {found[0].message}"
            if not option.figure.alt.strip():
                return "a figure has no alt text"
    return kit.proves(params, drawn)


def question_self_test(kit: QuestionKit, params: Params, name: str) -> list[Finding]:
    """The first seed that goes wrong, or too few different questions; none when all is well. Run
    it only on params with no findings."""
    seen: set[str] = set()
    for seed in SEEDS:
        try:
            drawn = kit.draw(params, named(seed, name))
            wrong = _wrong(kit, params, drawn)
        except Exception as error:  # noqa: BLE001 — any kit failure is reported, never raised
            wrong = f"the kit failed ({error})"
        if wrong is not None:
            return [Finding(SEED, "kit", f"seed {seed}: {wrong}")]
        seen.add(repr(drawn))
    if len(seen) < DISTINCT:
        word = "question" if len(seen) == 1 else "questions"
        said = f"seeds 0–19 give {len(seen)} different {word}; at least {DISTINCT} are needed"
        return [Finding(ALIKE, "params", said)]
    return []
