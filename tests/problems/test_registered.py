"""One kit base (second audit, part 8, R4): both families register into their own registry, read
their schema one way, and a problem kit's mistakes are records."""

from typing import Any

import pytest
from code_problems import registry  # noqa: F401  (each kit registers as its module is read)
from code_problems.kit import Kit, Mistake
from code_problems.questions.kit import QuestionKit
from code_problems.registered import Registered, schema_of


def test_each_family_keeps_its_own_kits() -> None:
    assert Kit.KITS and QuestionKit.KITS
    assert vars(Kit)["KITS"] is not vars(QuestionKit)["KITS"]
    assert all(isinstance(kit, Kit) for kit in Kit.KITS.values())
    assert all(isinstance(kit, QuestionKit) for kit in QuestionKit.KITS.values())
    assert issubclass(Kit, Registered) and issubclass(QuestionKit, Registered)


def test_every_kit_reads_its_schema_one_way() -> None:
    for kit in (*Kit.KITS.values(), *QuestionKit.KITS.values()):
        assert kit.schema == schema_of(kit.name), kit.name


def test_a_problem_kit_s_mistakes_are_records() -> None:
    for kit in Kit.KITS.values():
        assert kit.mistakes and all(isinstance(m, Mistake) for m in kit.mistakes.values())
        assert all(m.says for m in kit.mistakes.values()), kit.name


def test_a_second_kit_of_one_name_is_refused() -> None:
    name = next(iter(QuestionKit.KITS))
    body: dict[str, Any] = {"name": name}
    with pytest.raises(AssertionError, match="two kits are named"):
        type("Again", (QuestionKit,), body)
    assert type(QuestionKit.KITS[name]).__name__ != "Again"
