"""A proposal kind is one class (AI kinds spec, A1)."""

from typing import get_args

from code_api.ai.services import RUBRICS
from code_api.assist._kinds import KindName, ProposalKind


def test_each_kind_names_its_site_prompt_and_rubric() -> None:
    assert {name: (k.site, k.prompt) for name, k in ProposalKind.KINDS.items()} == {
        "block": ("page-drafting", "draft-block@1"),
        "resource": ("resource-suggestion", "suggest-resource@1"),
        "figure": ("figure-data", "draft-figure@1"),
    }
    assert all(kind.rubric is RUBRICS[name] for name, kind in ProposalKind.KINDS.items())


def test_the_api_s_kinds_are_the_classes() -> None:
    assert set(get_args(KindName)) == set(ProposalKind.KINDS)


def test_only_a_figure_is_applied_through_the_composer() -> None:
    assert {n for n, k in ProposalKind.KINDS.items() if not k.applied_here} == {"figure"}
    assert {n for n, k in ProposalKind.KINDS.items() if not k.replays} == {"resource"}
