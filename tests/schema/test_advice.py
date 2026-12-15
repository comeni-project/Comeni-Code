"""Advice on a node that parsed: what a person should still write (M8.2 D6)."""

from pathlib import Path

import pytest
from schema.content_helpers import content_root, make_asked_node, make_node

from code_schema import read_content
from code_schema.advice import advice
from code_schema.cli import main

Captured = pytest.CaptureFixture[str]


def test_a_node_without_try_questions_is_advised_cs0340(tmp_path: Path) -> None:
    root = content_root(tmp_path)
    make_node(root, "salmon")
    content = read_content(root)
    found = advice(content.nodes["salmon"], where="salmon/")
    assert [(p.file, p.line, p.code, p.refuses) for p in found] == [
        ("salmon/node.yaml", 1, "CS0340", False)
    ]


def test_a_node_with_a_try_question_is_not_advised(tmp_path: Path) -> None:
    root = content_root(tmp_path)
    make_asked_node(root, "salmon")
    content = read_content(root)
    assert content.problems == ()
    assert advice(content.nodes["salmon"], where="salmon/") == []


def test_validate_prints_the_advice_as_a_warning_and_exits_0(
    tmp_path: Path, capsys: Captured
) -> None:
    root = content_root(tmp_path)
    make_node(root, "salmon")
    assert main(["validate", str(root)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "salmon/node.yaml:1: CS0340 the node has no try questions "
        "— learners can mark it known only on their own word",
        "1 node, no problems, 1 warning",
    ]
