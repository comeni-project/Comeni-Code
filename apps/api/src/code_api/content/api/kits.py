"""What the problem builder knows about each kit (M6.8b spec, M6PB.4): its rung, a line on it, its
params' schema, its mistakes with a line each, and an example with its sample computed. Read from
code-problems' registry, the one place kits are declared. And each figure kit, as the composer
offers it (part 8 spec, K5)."""

from typing import Any

from code_problems import QUESTION_KITS, Case, Rng, registry
from code_problems.kit import Kit
from django.http import HttpRequest
from ninja import Router, Schema

from code_api.accounts.access import studio
from code_api.accounts.services import Role
from code_api.content.schemas import KitMistakeOut, ProblemKitOut, QuestionKitOut
from code_figures import FigureKit, derived

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))
questions = Router(tags=["studio"], auth=studio(Role.AUTHOR))
figures = Router(tags=["studio"], auth=studio(Role.AUTHOR))


def _kit_out(kit: Kit) -> ProblemKitOut:
    sample = kit.example["sample"]
    seed, params = sample["seed"], sample["params"]
    assert isinstance(seed, int) and isinstance(params, dict)
    dataset = kit.generate(params, Rng(seed))
    return ProblemKitOut(
        name=kit.name,
        rung=kit.rung,
        about=kit.about,
        params_schema=dict(kit.schema),
        mistakes=[KitMistakeOut(name=name, says=m.says) for name, m in kit.mistakes.items()],
        example={key: dict(value) for key, value in kit.example.items()},
        sample_dataset=dataset.text,
        sample_output=kit.solve(Case(params, dataset, "")),
    )


@router.get(
    "", response=list[ProblemKitOut], summary="The problem kits, as the builder offers them"
)
def problem_kits(request: HttpRequest) -> list[ProblemKitOut]:
    return [_kit_out(kit) for kit in sorted(registry.KITS.values(), key=lambda kit: kit.name)]


@questions.get(
    "", response=list[QuestionKitOut], summary="The question kits, as the exam builder offers them"
)
def question_kits(request: HttpRequest) -> list[QuestionKitOut]:
    return [
        QuestionKitOut(
            name=kit.name,
            kind=kit.kind,
            about=kit.about,
            slots=list(kit.slots),
            params_schema=dict(kit.schema),
            example=dict(kit.example),
        )
        for kit in sorted(QUESTION_KITS.values(), key=lambda kit: kit.name)
    ]


class FigureTaskOut(Schema):
    """A task a learner may do with a kit's figures (M6FA.2), and its fields' schema."""

    name: str
    fields_schema: dict[str, Any]


class FigureKitOut(Schema):
    """A figure kit as the composer offers it (part 8 spec, K5): its data's schema, a starter and
    what the starter derives, for Choose's drawing, and what a learner may do with its figures."""

    name: str
    data_schema: dict[str, Any]
    starter: dict[str, Any]
    derived: dict[str, Any]
    tasks: list[FigureTaskOut]


@figures.get(
    "", response=list[FigureKitOut], summary="The figure kits, as the composer offers them"
)
def figure_kits(request: HttpRequest) -> list[FigureKitOut]:
    return [
        FigureKitOut(
            name=kit.name,
            data_schema=dict(kit.schema),
            starter=dict(kit.starter),
            derived=derived(kit.name, kit.starter),
            tasks=[
                FigureTaskOut(name=n, fields_schema=dict(t.schema)) for n, t in kit.tasks.items()
            ],
        )
        for kit in sorted(FigureKit.KITS.values(), key=lambda kit: kit.name)
    ]
