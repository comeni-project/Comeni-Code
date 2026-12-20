"""The index and its rebuild (spec M1P5): all or nothing, the same twice, converging after edits.

Reads only the part 4 fixtures, or copies of them in tmp_path (R1). Needs Compose's Postgres.
"""

import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from places import SALMON
from schema.content_helpers import SMALL_POOL

from code_api.content import index, live
from code_api.content.index import content_digest, rebuild_index
from code_api.content.models import IndexBuild, Node, Provider, Region
from code_schema import (
    Level,
    TextBlock,
    read_content,
    read_node,
    write_node_folder,
)
from code_schema import Link as SchemaLink
from code_schema import Node as SchemaNode

pytestmark = pytest.mark.django_db


def dump() -> tuple[list[Any], ...]:
    """Every row of the index, sorted: two equal dumps are the same index."""
    return (
        sorted(Region.objects.values_list("id", "name", "position")),
        sorted(Node.objects.values_list("id", "folder", "document")),
    )


def copy_of_fixtures(tmp_path: Path) -> Path:
    root = tmp_path / "content"
    shutil.copytree(SALMON, root)
    return root


def test_the_fixtures_rebuild_into_the_index() -> None:
    content = read_content(SALMON)
    build = rebuild_index(SALMON, commit="abc123")
    assert build.outcome == IndexBuild.Outcome.APPLIED
    assert (build.node_count, build.problems, build.commit) == (26, [], "abc123")
    assert len(build.digest) == 64
    assert (Node.objects.count(), Region.objects.count()) == (26, 6)
    assert live.current().folders["salmon"] == "transcriptomics/salmon"
    assert live.node("salmon") == content.nodes["salmon"]
    assert list(Region.objects.order_by("position").values_list("id", flat=True)) == list(
        content.regions
    )


def test_two_rebuilds_give_the_same_index() -> None:
    first = rebuild_index(SALMON)
    before = dump()
    second = rebuild_index(SALMON)
    assert dump() == before
    assert second.digest == first.digest
    assert IndexBuild.objects.filter(outcome=IndexBuild.Outcome.APPLIED).count() == 2


def test_a_folder_with_problems_changes_nothing(tmp_path: Path) -> None:
    rebuild_index(SALMON)
    before = dump()
    root = copy_of_fixtures(tmp_path)
    shutil.rmtree(root / "statistics" / "em-algorithm")
    expected = [str(problem) for problem in read_content(root).problems]
    assert expected  # salmon, kallisto and variational-bayes-em now point at nothing

    build = rebuild_index(root)

    assert build.outcome == IndexBuild.Outcome.REFUSED
    assert (build.problems, build.node_count) == (expected, 25)
    assert dump() == before
    assert IndexBuild.objects.filter(outcome=IndexBuild.Outcome.APPLIED).count() == 1


def test_the_digest_tracks_the_index_only(tmp_path: Path) -> None:
    root = copy_of_fixtures(tmp_path)
    first = content_digest(root, read_content(root))
    (root / "README.md").write_text("A readme is not part of the index.\n", encoding="utf-8")
    assert content_digest(root, read_content(root)) == first
    body = root / "statistics" / "likelihood" / "body.md"
    body.write_text(body.read_text(encoding="utf-8") + "One more line.\n", encoding="utf-8")
    assert content_digest(root, read_content(root)) != first


def test_a_failure_while_writing_leaves_the_old_index(monkeypatch: pytest.MonkeyPatch) -> None:
    rebuild_index(SALMON)
    before = dump()

    def fail(root: object, content: object) -> list[object]:
        raise RuntimeError("the database went away")

    monkeypatch.setattr(index, "_image_rows", fail)
    with pytest.raises(RuntimeError):
        rebuild_index(SALMON)
    assert dump() == before
    assert IndexBuild.objects.count() == 1


def edit(root: Path) -> None:
    """A claim changed, a node removed with the link to it, a node added, needs reordered."""
    regions = set(read_content(root).regions)

    def node(folder: str) -> SchemaNode:
        read, problems = read_node(root / folder, regions=regions, root=root)
        assert read is not None and problems == []
        return read

    likelihood = node("statistics/likelihood")
    write_node_folder(
        replace(likelihood, claim="Likelihood is how probable a model makes the data you saw."),
        root / "statistics" / "likelihood",
    )
    salmon = node("transcriptomics/salmon")
    write_node_folder(
        replace(
            salmon,
            needs=tuple(reversed(salmon.needs)),
            goes_deeper=tuple(
                link for link in salmon.goes_deeper if link.node != "abundance-uncertainty"
            ),
        ),
        root / "transcriptomics" / "salmon",
    )
    shutil.rmtree(root / "statistics" / "abundance-uncertainty")
    write_node_folder(
        SchemaNode(
            id="paired-end-reads",
            title="Paired-end reads",
            claim="Paired-end reads are the two ends of one fragment, read towards each other.",
            region="sequencing",
            level=Level.FOUNDATIONS,
            minutes=8,
            blocks=(
                TextBlock(
                    "Both ends of a fragment are read, which pins down where it came from.\n"
                ),
            ),
            needs=(
                SchemaLink(
                    node="short-read-sequencing",
                    reason="Paired-end reads come from a short-read sequencer.",
                ),
            ),
        ),
        root / "sequencing" / "paired-end-reads",
    )


def test_a_rebuild_after_an_edit_equals_a_fresh_build(tmp_path: Path) -> None:
    root = copy_of_fixtures(tmp_path)
    rebuild_index(root)
    edit(root)
    assert read_content(root).problems == ()

    rebuild_index(root)
    after_edit = dump()
    Node.objects.all().delete()
    Region.objects.all().delete()
    rebuild_index(root)

    assert dump() == after_edit
    nodes = live.current().nodes
    assert nodes["likelihood"].claim.startswith("Likelihood is how probable")
    assert "abundance-uncertainty" not in nodes
    assert "paired-end-reads" in nodes
    assert [link.node for link in nodes["salmon"].needs] == [
        link.node for link in reversed(read_content(SALMON).nodes["salmon"].needs)
    ]


def test_the_digest_covers_providers_yaml(tmp_path: Path) -> None:
    before = content_digest(SALMON, read_content(SALMON))
    root = copy_of_fixtures(tmp_path)
    registry = root / "providers.yaml"
    registry.write_text(registry.read_text().replace("Khan Academy", "Khan academy"))
    assert content_digest(root, read_content(root)) != before


def test_a_warning_does_not_refuse_a_build(tmp_path: Path) -> None:
    # M4.2 (spec M4E.4): only errors refuse; an applied build keeps no problems.
    root = copy_of_fixtures(tmp_path)
    # A node with no pool of its own, so no figure loses its placement (M6.6b gave de Bruijn one).
    (root / "algorithms" / "graphs" / "exam.yaml").write_text(SMALL_POOL)
    build = rebuild_index(root)
    assert build.outcome == IndexBuild.Outcome.APPLIED
    assert build.problems == []
    # The warned pool is stored all the same (#150).
    graphs = live.node("graphs")
    assert graphs is not None and len(graphs.exam) == 3


def test_a_refused_build_leaves_the_resources_standing(tmp_path: Path) -> None:
    rebuild_index(SALMON)
    root = copy_of_fixtures(tmp_path)
    (root / "providers.yaml").unlink()
    build = rebuild_index(root)
    assert build.outcome == IndexBuild.Outcome.REFUSED
    found = live.node("de-bruijn-graphs")
    assert found is not None and len(found.resources) == 3
    assert Provider.objects.count() == 3


def test_the_digest_covers_exam_yaml(tmp_path: Path) -> None:
    before = content_digest(SALMON, read_content(SALMON))
    root = copy_of_fixtures(tmp_path)
    exam = root / "transcriptomics" / "tpm" / "exam.yaml"
    exam.write_text(exam.read_text().replace("answer: 750000", "answer: 750001"))
    assert content_digest(root, read_content(root)) != before
