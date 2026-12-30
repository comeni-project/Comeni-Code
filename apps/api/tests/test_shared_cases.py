"""The rules written in both languages, held to one file of cases each (N5; the second audit's
part 7): the web's tests read the same files."""

import json
from typing import Any
from uuid import uuid4

import pytest
from code_problems.rng import Rng
from places import FIXTURES

from code_api.accounts.models import User
from code_api.assist._replay import Replay, resolve
from code_api.learning import evidence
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


@pytest.mark.django_db
@pytest.mark.parametrize("case", _cases("evidence-fingerprints.json"), ids=lambda c: c["name"])
def test_postgres_and_the_browser_read_one_fingerprint(case: dict[str, Any]) -> None:
    ada = User.objects.create_user("ada@example.org")
    raw = [{"id": identity} for identity in case["ids"]]
    evidence.store(ada, evidence.read(raw))
    assert evidence.fingerprint(ada) == case["fingerprint"]


@pytest.mark.django_db
def test_an_entry_the_web_writes_is_handed_back_as_written() -> None:
    ada = User.objects.create_user("ada@example.org")
    for case in _cases("evidence-entries.json"):
        evidence.store(ada, evidence.read([case["entry"] | {"id": str(uuid4())}]))
    back = [entry | {"id": None} for entry in evidence.after(ada, 0)[0]]
    assert back == [case["entry"] | {"id": None} for case in _cases("evidence-entries.json")]
