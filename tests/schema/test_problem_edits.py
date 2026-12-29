"""A problem set and removed whole (M6.7 spec, M6PR.6): the file and its block in one edit, read
back as the folder would be; the block is not deleted on its own."""

import time

import pytest
from places import SALMON
from schema.content_helpers import reread as written_and_read
from schema.test_problem_file import PROBLEM

from code_schema import read_content
from code_schema.blocks import ProblemBlock
from code_schema.edits import (
    DeleteBlock,
    EditError,
    InsertBlock,
    RemoveProblem,
    SetProblem,
)
from code_schema.node import Node

CONTENT = read_content(SALMON)
TPM = CONTENT.nodes["tpm"]


def reread(node: Node) -> Node:
    return written_and_read(node, CONTENT)


def test_a_problem_is_set_with_its_block_and_reads_back() -> None:
    from code_schema.blocks import CalloutBlock

    node = InsertBlock(
        at=len(TPM.blocks),
        block=CalloutBlock(
            "Every edge appears once", "A pair read twice is one edge.\n", "misconception"
        ),
    ).run(TPM)
    once = reread(SetProblem(text=PROBLEM).run(node))
    assert once.problem is not None and once.problem.text == PROBLEM
    assert sum(isinstance(b, ProblemBlock) for b in once.blocks) == 1
    assert isinstance(once.blocks[-1], ProblemBlock)
    twice = reread(SetProblem(text=PROBLEM.replace("Construct", "Build")).run(once))
    assert twice.problem is not None and twice.problem.title == "Build a de Bruijn graph"
    assert sum(isinstance(b, ProblemBlock) for b in twice.blocks) == 1
    gone = reread(RemoveProblem().run(twice))
    assert gone.problem is None and not any(isinstance(b, ProblemBlock) for b in gone.blocks)


def test_a_failing_problem_is_refused_with_its_problems() -> None:
    with pytest.raises(EditError) as refused:
        SetProblem(text=PROBLEM.replace("kit: de-bruijn-edges", "kit: walk")).run(TPM)
    assert [p.code for p in refused.value.problems] == ["CS1106"]


def test_the_problem_block_is_not_deleted_alone() -> None:
    dbg = CONTENT.nodes["de-bruijn-graphs"]
    at = next(i for i, b in enumerate(dbg.blocks) if isinstance(b, ProblemBlock))
    with pytest.raises(EditError, match="problem"):
        DeleteBlock(at=at).run(dbg)


def test_the_fixture_problem_runs_its_self_test_in_under_a_second() -> None:
    from code_schema import problem_file

    dbg = CONTENT.nodes["de-bruijn-graphs"]
    assert dbg.problem is not None and dbg.problem.kit == "de-bruijn-edges"
    problem_file._run.cache_clear()  # noqa: SLF001 — time the run, not the cache
    started = time.perf_counter()
    reread(dbg)
    assert time.perf_counter() - started < 1.0
