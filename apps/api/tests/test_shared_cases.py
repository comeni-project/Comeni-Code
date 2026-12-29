"""The rules written in both languages, held to one file of cases each (N5; the second audit's
part 7): the web's tests read the same files."""

import json
from typing import Any

import pytest
from code_problems.rng import Rng
from places import FIXTURES

from code_api.assist._replay import Replay, resolve
from code_api.learning.evidence import _ENTRY
from code_schema.images import NAME


def _cases(name: str) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = json.loads((FIXTURES / name).read_text())["cases"]
    return cases


@pytest.mark.parametrize("case", _cases("resolution-cases.json"), ids=lambda c: c["name"])
def test_conflict_resolution(case: dict[str, Any]) -> None:
    replay = Replay(case["candidate"], case["conflicts"])
    if case.get("refused"):
        with pytest.raises(ValueError):
            resolve(replay, case["choices"])
    else:
        assert resolve(replay, case["choices"]) == case["value"]


@pytest.mark.parametrize("case", _cases("rng-cases.json"), ids=lambda c: f"{c['seed']}-{c['n']}")
def test_splitmix64(case: dict[str, Any]) -> None:
    drawn = Rng(int(case["seed"]))
    assert [drawn.below(case["n"]) for _ in case["draws"]] == case["draws"]


@pytest.mark.parametrize("case", _cases("image-names.json"), ids=lambda c: c["name"])
def test_an_image_name_the_web_gives_is_one_the_server_takes(case: dict[str, Any]) -> None:
    assert NAME.match(case["name"]), case["name"]


@pytest.mark.parametrize("case", _cases("evidence-entries.json"), ids=lambda c: c["name"])
def test_an_entry_the_web_writes_is_one_the_server_takes(case: dict[str, Any]) -> None:
    taken = _ENTRY.validate_python(case["entry"])
    assert taken.kind == case["event"]["kind"]
