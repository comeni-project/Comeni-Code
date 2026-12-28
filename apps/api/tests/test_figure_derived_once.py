"""A figure's derived values are worked out once, as it is read, and kept on it (N3; the second
audit: up to three times a read before)."""

from typing import Any

import pytest
import yaml
from places import SALMON

from code_api.content.schemas import FigureOut
from code_figures import FigureKit, derived
from code_schema.node import read_node

FOLDER = SALMON / "algorithms/de-bruijn-graphs"
REGIONS = {
    region["id"] for region in yaml.safe_load((SALMON / "regions.yaml").read_text())["regions"]
}


def test_reading_and_serving_a_node_derives_each_figure_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[Any] = []  # the data each derive was asked of
    for kit in FigureKit.KITS.values():
        real = kit.derive

        def counted(data: Any, real: Any = real) -> dict[str, object]:
            calls.append(data)
            made: dict[str, object] = real(data)
            return made

        monkeypatch.setattr(kit, "derive", counted)
    node, problems = read_node(FOLDER, regions=REGIONS, root=SALMON)
    assert node is not None and problems == []
    served = [FigureOut.of(figure) for figure in node.figures]
    # The kit an exam question is drawn by derives its own drawings; the files are counted here.
    files = [figure.data for figure in node.figures]
    assert sum(data in files for data in calls) == len(files) == len(served)
    monkeypatch.undo()
    for figure, out in zip(node.figures, served, strict=True):  # what was kept is what derives
        assert out.derived == derived(figure.component, figure.data, figure.interact)
