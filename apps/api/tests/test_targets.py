"""A skeleton's need targets and score keys, read and written in one place (part 7 spec, E2)."""

import json
from typing import Any

import pytest
from places import FIXTURES

from code_api.requests.targets import (
    NeedKey,
    NodeTarget,
    StubKey,
    StubTarget,
    need_target,
    score_key,
)

CASES: dict[str, Any] = json.loads((FIXTURES / "targets.json").read_text())


def _target(found: NodeTarget | StubTarget) -> dict[str, str]:
    return {"kind": "node" if isinstance(found, NodeTarget) else "stub", "id": found.id}


@pytest.mark.parametrize("case", CASES["needs"]["read"], ids=lambda case: case["text"])
def test_a_need_target_reads_and_writes_back(case: dict[str, Any]) -> None:
    found = need_target(case["text"])
    assert _target(found) == case["target"] and str(found) == case["text"]


@pytest.mark.parametrize("text", CASES["needs"]["refused"])
def test_a_need_target_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        need_target(text)


@pytest.mark.parametrize("case", CASES["scores"]["read"], ids=lambda case: case["text"])
def test_a_score_key_reads_and_writes_back(case: dict[str, Any]) -> None:
    found = score_key(case["text"])
    if isinstance(found, StubKey):
        assert {"kind": "stub", "stub": found.stub} == case["key"]
    else:
        assert isinstance(found, NeedKey)
        assert {"kind": "need", "stub": found.stub, "target": str(found.target)} == case["key"]
    assert str(found) == case["text"]


@pytest.mark.parametrize("text", CASES["scores"]["refused"])
def test_a_score_key_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        score_key(text)


def test_a_stub_target_names_its_stub() -> None:
    assert StubTarget("s1").id == "s1" and str(NodeTarget("tpm")) == "node/tpm"
