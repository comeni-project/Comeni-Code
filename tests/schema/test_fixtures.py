"""The Salmon fixtures (spec M1P4): real content the validator accepts, and the route's shape.

Parts 5 and 6 load the same folder as their graph.
"""

from pathlib import Path

import pytest

from code_schema.blocks import Callout, Figure, Try, write_blocks
from code_schema.cli import main
from code_schema.content import Content, read_content
from code_schema.node import Level
from code_schema.questions import ChoiceAnswer, NumberAnswer, Option
from code_schema.writer import write_exam_yaml, write_node_yaml

ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "salmon"

ROUTE = {
    "dna-and-genes",
    "gene-expression",
    "splicing",
    "transcripts-and-isoforms",
    "short-read-sequencing",
    "fastq-and-quality-scores",
    "rna-seq-libraries",
    "k-mers",
    "sequence-alignment",
    "read-mapping",
    "multi-mapping-reads",
    "probability",
    "likelihood",
    "mixture-models",
    "em-algorithm",
    "tpm",
    "salmon",
}

# Each attached node, and every link that points at it: (kind, from).
ATTACHED = {
    "pufferfish-index": {("goes-deeper", "salmon")},
    "salmon-bias-models": {("goes-deeper", "salmon")},
    "decoy-sequences": {("goes-deeper", "salmon")},
    "variational-bayes-em": {("goes-deeper", "salmon"), ("goes-deeper", "em-algorithm")},
    "abundance-uncertainty": {("goes-deeper", "salmon")},
    "de-bruijn-graphs": {("goes-deeper", "k-mers"), ("needs", "pufferfish-index")},
    "graphs": {("needs", "de-bruijn-graphs")},
    "dynamic-programming": {("goes-deeper", "sequence-alignment")},
    "kallisto": {("related", "salmon")},
}

LEVELS = list(Level)


@pytest.fixture(scope="module")
def content() -> Content:
    return read_content(ROOT)


def needs_closure(content: Content, start: str) -> set[str]:
    """Every node a learner walks through to reach `start`, and `start` itself."""
    seen: set[str] = set()
    stack = [start]
    while stack:
        node_id = stack.pop()
        if node_id not in seen:
            seen.add(node_id)
            stack.extend(link.node for link in content.nodes[node_id].needs)
    return seen


def incoming(content: Content, target: str) -> set[tuple[str, str]]:
    links: set[tuple[str, str]] = set()
    for node in content.nodes.values():
        for kind, group in (
            ("needs", node.needs),
            ("goes-deeper", node.goes_deeper),
            ("related", node.related),
        ):
            links |= {(kind, node.id) for link in group if link.node == target}
    return links


def test_the_fixtures_have_no_problems(content: Content) -> None:
    assert [str(problem) for problem in content.problems] == []
    assert len(content.nodes) == 26


def test_the_command_accepts_them(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", str(ROOT)]) == 0
    # 24 of the 26 hold no try question: CS0340, a warning (M8.2 D6).
    assert capsys.readouterr().out.splitlines()[-1] == "26 nodes, no problems, 24 warnings"


def test_every_node_yaml_is_canonical(content: Content) -> None:
    for node_id, folder in content.folders.items():
        written = (ROOT / folder / "node.yaml").read_text(encoding="utf-8")
        assert written == write_node_yaml(content.nodes[node_id]), node_id


def test_the_route_to_salmon_is_the_seventeen_nodes(content: Content) -> None:
    assert needs_closure(content, "salmon") == ROUTE


def test_the_route_starts_only_at_first_steps(content: Content) -> None:
    starts = {node_id for node_id in ROUTE if not content.nodes[node_id].needs}
    assert starts == {"dna-and-genes", "probability"}
    assert {content.nodes[node_id].level for node_id in starts} == {Level.FIRST_STEPS}


def test_no_need_points_to_a_harder_level(content: Content) -> None:
    climbs = [
        (node.id, link.node)
        for node in content.nodes.values()
        for link in node.needs
        if LEVELS.index(content.nodes[link.node].level) > LEVELS.index(node.level)
    ]
    assert climbs == []


def test_each_attached_node_hangs_off_by_its_links(content: Content) -> None:
    assert set(content.nodes) == ROUTE | set(ATTACHED)
    for node_id, links in ATTACHED.items():
        assert incoming(content, node_id) == links, node_id


def test_kallisto_and_salmon_are_peers(content: Content) -> None:
    assert [link.node for link in content.nodes["salmon"].related] == ["kallisto"]
    assert [link.node for link in content.nodes["kallisto"].related] == ["salmon"]


# M3 part 1: what parts 5 and 6 draw (spec M3P1.5).


def test_khan_academy_is_linked_never_embedded(content: Content) -> None:
    """The operator's decision on issue 76 (tutor spec T4.2, T5.3): link it, never play it."""
    khan = content.providers["khan-academy"]
    assert (khan.embed, khan.players) == (False, ())
    cited = [
        resource
        for node in content.nodes.values()
        for resource in node.resources
        if resource.provider == "khan-academy"
    ]
    assert cited, "the fixtures still link Khan Academy somewhere"
    assert {(resource.display, resource.video) for resource in cited} == {("link", "")}


def test_de_bruijn_graphs_links_a_video_and_two_readings(content: Content) -> None:
    # Its video was embedded until issue 76: Khan Academy is linked, never embedded. An embedded
    # resource returns with content, at the end of the MVP (issue 89).
    node = content.nodes["de-bruijn-graphs"]
    assert [resource.display for resource in node.resources] == ["link", "link", "link"]
    assert (node.resources[0].provider, node.resources[0].kind) == ("khan-academy", "video")
    assert node.resources[0].part == ""  # the real video is 4:41; the board's range was invented


def test_the_routes_first_stop_links_a_video_and_asks_one_question(content: Content) -> None:
    node = content.nodes["dna-and-genes"]
    assert node.level.value == "first-steps"
    video = node.resources[0]
    assert (video.kind, video.provider, video.display) == ("video", "khan-academy", "link")
    assert [question.id for question in node.questions] == ["base-pairing"]
    assert node.questions[0].kind == "choice"


def test_another_node_has_a_linked_resource_alone(content: Content) -> None:
    node = content.nodes["read-mapping"]
    assert [resource.display for resource in node.resources] == ["link"]


DOMAIN = {
    "read-tiling": "read-tiling",
    "kmer-window": "kmer-window",
    "compare-graphs": "compare-graphs",
    "graph-artifacts": "graph-artifacts",
    "kmer-path": "kmer-graph",
}


def test_de_bruijn_graphs_holds_the_five_domain_figures(content: Content) -> None:
    """The L5 board's Figures 1-4 and its kmer-graph try, from the same reads (M6.6a, M6DC.6)."""
    node = content.nodes["de-bruijn-graphs"]
    components = {figure.stem: figure.component for figure in node.figures}
    assert {stem: components.get(stem) for stem in DOMAIN} == DOMAIN
    placed = [block.file for block in node.blocks if isinstance(block, Figure)]
    for stem in ("read-tiling", "kmer-window", "compare-graphs", "graph-artifacts"):
        assert placed.count(stem) == 1, stem
    assert "kmer-path" not in placed  # it is the try's figure, not a block
    path = next(figure for figure in node.figures if figure.stem == "kmer-path")
    assert path.data["spell"] == "hidden"


def test_the_green_path_try_shows_the_kmer_graph(content: Content) -> None:
    node = content.nodes["de-bruijn-graphs"]
    green = next(question for question in node.questions if question.id == "green-path")
    assert green.figure == "kmer-path"
    assert green.ask == "Follow the green path. What does it spell?"
    assert green.answer == ChoiceAnswer(
        options=(
            Option(text="ACGTTAG", right=True),
            Option(text="ACGTCAG"),
            Option(text="ACGGTTAG"),
        )
    )
    assert green.hints == ("Each step to the next k-mer adds exactly one letter.",)


def test_de_bruijn_graphs_asks_one_question_of_each_kind(content: Content) -> None:
    node = content.nodes["de-bruijn-graphs"]
    assert [question.kind for question in node.questions] == [
        "number",
        "choice",
        "sequence",
        "choice",  # green-path, a choice beside its figure
        "figure",  # trace-the-path, answered by tracing it (M6.6b)
        "order",
    ]
    assert all(question.hints and question.rationale for question in node.questions)
    number = node.questions[0]
    assert number.answer == NumberAnswer(value=5)


def test_every_question_is_asked_where_its_marker_is(content: Content) -> None:
    node = content.nodes["de-bruijn-graphs"]
    for question in node.questions:
        assert Try(question.id) in node.blocks


def test_every_body_round_trips_through_blocks(content: Content) -> None:
    for node in content.nodes.values():
        assert write_blocks(node.blocks) == node.body, node.id


def test_the_tpm_node_carries_a_misconception(content: Content) -> None:
    kinds = [block.kind for block in content.nodes["tpm"].blocks if isinstance(block, Callout)]
    assert kinds == ["misconception"]


def test_the_tpm_node_carries_an_exam_pool_of_every_kind(content: Content) -> None:
    # M4.2 (spec M4E.8), grown in M4.8c (M4Q.7): every answer kind, one misconception, one
    # question at its own level.
    exam = content.nodes["tpm"].exam
    assert len(exam) == 6
    assert {question.kind for question in exam} == {"choice", "number", "sequence", "order"}
    assert [question.level for question in exam if question.level] == [Level.FOUNDATIONS]
    named = [
        option.misconception
        for question in exam
        if isinstance(question.answer, ChoiceAnswer)
        for option in question.answer.options
        if option.misconception
    ]
    assert named and set(named) == {"TPM is not a count of reads"}


# Placement asks these about a route to Salmon, beside TPM (M8.3 P7).
PLACED = {
    "dna-and-genes",
    "em-algorithm",
    "gene-expression",
    "k-mers",
    "likelihood",
    "probability",
    "read-mapping",
    "transcripts-and-isoforms",
}


def test_placement_has_stops_to_ask(content: Content) -> None:
    pools = {name: content.nodes[name].exam for name in PLACED}
    assert {name: len(pool) for name, pool in pools.items()} == dict.fromkeys(PLACED, 4)
    kinds = {question.kind for pool in pools.values() for question in pool}
    assert kinds == {"choice", "number", "sequence", "order"}


def test_every_exam_yaml_is_canonical(content: Content) -> None:
    pooled = [node_id for node_id, node in content.nodes.items() if node.exam]
    assert set(pooled) == {"de-bruijn-graphs", "tpm"} | PLACED
    for node_id in pooled:
        written = (ROOT / content.folders[node_id] / "exam.yaml").read_text(encoding="utf-8")
        assert written == write_exam_yaml(content.nodes[node_id]), node_id


def test_every_resource_cites_a_listed_provider(content: Content) -> None:
    assert set(content.providers) == {"khan-academy", "openstax", "galaxy-training"}
    for node in content.nodes.values():
        for resource in node.resources:
            assert resource.provider in content.providers


def test_no_fixture_node_is_about_galaxy(content: Content) -> None:
    # Galaxy Training is a resource a node may cite; a node about Galaxy is not written.
    assert not [node for node in content.nodes.values() if "galaxy" in node.id]
