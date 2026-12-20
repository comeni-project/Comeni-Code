"""Content folders built in tmp_path for the tests of read_content, the graph rules and the command.

Tests never read the real content repository (R1).
"""

from pathlib import Path

from code_schema import Content, Node, NodeFiles, node_texts, parse_node_files
from code_schema.content import read_content

REGIONS = "regions:\n  - id: sequence-analysis\n    name: Sequence analysis\n"


def node_yaml(title: str = "Salmon", level: str = "intermediate", links: str = "") -> str:
    """A valid node.yaml of six lines; links, when given, start on line 7."""
    return (
        f"schema: 1\ntitle: {title}\n"
        f"claim: {title} is a node written for this test.\n"
        f"region: sequence-analysis\nlevel: {level}\nminutes: 10\n{links}"
    )


def make_node(
    root: Path, folder: str, *, title: str = "Salmon", level: str = "intermediate", links: str = ""
) -> Path:
    path = root / folder
    path.mkdir(parents=True)
    (path / "node.yaml").write_text(node_yaml(title, level, links), encoding="utf-8")
    (path / "body.md").write_text("A body.\n", encoding="utf-8")
    return path


# A try question and the body that asks it: a node with one is given no advice (M8.2 D6).
TRY = """try:
  - id: kmer-count
    kind: number
    ask: How many 5-mers does a 100-base read contain?
    answer: 96
    hints:
      - Every position where a window of width k still fits gives one k-mer.
    rationale: A read of length L has L − k + 1 k-mers.
"""
ASKED = "Prose.\n\n:::{try} kmer-count\n:::\n"


def make_asked_node(root: Path, folder: str, *, title: str = "Salmon") -> Path:
    """A node with a try question, so `code-schema validate` advises nothing about it."""
    path = make_node(root, folder, title=title, links=TRY)
    (path / "body.md").write_text(ASKED, encoding="utf-8")
    return path


def link(kind: str, target: str, reason: str = "A reason written for the test.") -> str:
    return f"{kind}:\n  - node: {target}\n    reason: {reason}\n"


def content_root(tmp_path: Path) -> Path:
    (tmp_path / "regions.yaml").write_text(REGIONS, encoding="utf-8")
    return tmp_path


def rendered(root: Path) -> list[str]:
    return [str(p) for p in read_content(root).problems]


PROVIDERS = """providers:
  - id: khan-academy
    name: Khan Academy
    licences: [YouTube embed]
    embed: true
    players: [youtube]
"""

RESOURCE = """resources:
  - kind: video
    provider: khan-academy
    url: https://www.youtube.com/watch?v=abc
    covers: Why overlapping reads are assembled through their k-mers.
    licence: YouTube embed
    display: embed
    level: introductory
    video: youtube:Jnk_4Maf5Fk
"""


def with_providers(root: Path) -> Path:
    (root / "providers.yaml").write_text(PROVIDERS, encoding="utf-8")
    return root


def exam_question(question_id: str) -> str:
    return (
        f"  - id: {question_id}\n"
        "    kind: number\n"
        "    title: How many reads does a 2 kb transcript at 10 reads per kb collect?\n"
        "    stem: How many reads does a 2 kb transcript at 10 reads per kb collect?\n"
        "    answer: 20\n"
        "    rationale: Reads scale with length at a fixed rate.\n"
    )


# Three questions: a pool that warns (CS0813) and never refuses (spec M4E.4).
SMALL_POOL = "exam:\n" + "".join(exam_question(f"q{n}") for n in range(3))


def reread(node: Node, content: Content) -> Node:
    """Write the node's files and read them back as a draft's save does; no problems allowed."""
    again, problems = parse_node_files(
        NodeFiles(node_texts(node)),
        node_id=node.id,
        regions=set(content.regions),
        providers=content.providers,
        where=f"{content.folders[node.id]}/",
    )
    assert problems == [], [str(problem) for problem in problems]
    assert again is not None
    return again
