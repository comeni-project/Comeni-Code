"""Reading the content reads each node's file once (the second audit: again for its link lines)."""

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from places import SALMON

from code_schema.content import read_content


def test_each_node_file_is_read_once(monkeypatch: pytest.MonkeyPatch) -> None:
    reads: Counter[Path] = Counter()
    text, raw = Path.read_text, Path.read_bytes

    def read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self.name == "node.yaml":
            reads[self] += 1
        return text(self, *args, **kwargs)

    def read_bytes(self: Path) -> bytes:
        if self.name == "node.yaml":
            reads[self] += 1
        return raw(self)

    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    content = read_content(SALMON)
    assert len(reads) == len(content.nodes) > 20
    assert set(reads.values()) == {1}


def test_a_figure_added_by_component_names_its_problems_by_its_own_file() -> None:
    """Part 5's review: a figure read once still names the file it will be (figures/chart.yaml)."""
    from code_schema.edits import AddFigure, EditError

    node = read_content(SALMON).nodes["tpm"]
    with pytest.raises(EditError) as refused:
        AddFigure(at=0, component="chart", alt=" ").run(node)
    assert {problem.file for problem in refused.value.problems} == {"figures/chart.yaml"}
