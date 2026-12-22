"""A problem kit and a question kit are each one class (part 8 spec, K4), registered as defined."""

import pytest
from code_problems import KITS, QUESTION_KITS, Kit, QuestionKit


def test_every_problem_kit_is_a_class_registered_by_name() -> None:
    assert set(Kit.KITS) == {"count-kmers", "de-bruijn-edges"} == set(KITS)
    for name, kit in Kit.KITS.items():
        assert type(kit) is not Kit and isinstance(kit, Kit) and kit.name == name


def test_every_question_kit_is_a_class_registered_by_name() -> None:
    assert set(QuestionKit.KITS) == {"graph-artifact", "kmer-count", "kmer-walk"}
    assert set(QUESTION_KITS) == set(QuestionKit.KITS)
    for name, kit in QuestionKit.KITS.items():
        assert type(kit) is not QuestionKit and kit.name == name


@pytest.mark.parametrize("member", ["rules", "cost", "generate", "solve", "check"])
def test_a_problem_kit_does_its_work_in_methods(member: str) -> None:
    for kit in Kit.KITS.values():
        assert getattr(type(kit), member) is not getattr(Kit, member)
