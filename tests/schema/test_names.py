"""names.yaml: a node keeps its first name as its id (self-hosting part 3, I1–I3, I5)."""

from pathlib import Path

import pytest
from schema.content_helpers import content_root, link, make_node, rendered

from code_schema.content import read_content
from code_schema.files import NodeFiles


def named(root: Path, text: str) -> Path:
    (root / "names.yaml").write_text(text, encoding="utf-8")
    return root


def test_a_renamed_nodes_id_is_its_first_name_and_links_keep_it(tmp_path: Path) -> None:
    root = named(content_root(tmp_path), "renamed:\n  k-mers: [kmer-words, kmer-basics]\n")
    make_node(root, "algorithms/kmer-basics", title="K-mers")
    make_node(root, "salmon", links=link("needs", "k-mers"))
    content = read_content(root)
    assert [str(p) for p in content.problems] == []
    assert sorted(content.nodes) == ["k-mers", "salmon"]
    assert content.nodes["k-mers"].id == "k-mers"
    assert content.folders["k-mers"] == "algorithms/kmer-basics"


def test_a_node_may_take_its_first_name_back(tmp_path: Path) -> None:
    root = named(content_root(tmp_path), "renamed:\n  k-mers: [kmer-basics, k-mers]\n")
    make_node(root, "k-mers")
    assert rendered(root) == []


def test_a_link_by_a_later_name_says_the_id_to_write(tmp_path: Path) -> None:
    root = named(content_root(tmp_path), "renamed:\n  k-mers: [kmer-basics]\n")
    make_node(root, "kmer-basics")
    make_node(root, "salmon", links=link("needs", "kmer-basics"))
    assert rendered(root) == [
        "salmon/node.yaml:8: needs: CS0501 kmer-basics is a later name of k-mers — "
        "a link names the id, `k-mers`"
    ]


def test_a_link_to_a_removed_node_says_so(tmp_path: Path) -> None:
    root = named(content_root(tmp_path), "removed: [old-topic]\n")
    make_node(root, "salmon", links=link("needs", "old-topic"))
    assert rendered(root) == ["salmon/node.yaml:8: needs: CS0501 old-topic was removed"]


def test_a_rename_without_its_folder_is_one_problem(tmp_path: Path) -> None:
    root = named(content_root(tmp_path), "renamed:\n  k-mers: [kmer-basics]\n")
    make_node(root, "k-mers")  # the line was written, the folder not moved
    make_node(root, "salmon", links=link("needs", "k-mers"))
    assert rendered(root) == ["names.yaml:2: k-mers: CS0615 no folder is named kmer-basics"]


@pytest.mark.parametrize(
    ("names", "folder", "owner"),
    [
        ("renamed:\n  k-mers: [kmer-basics]\n", "k-mers", "a name of k-mers, now kmer-basics"),
        (
            "renamed:\n  k-mers: [words, kmer-basics]\n",
            "words",
            "a name of k-mers, now kmer-basics",
        ),
        ("removed: [old-topic]\n", "old-topic", "the name of old-topic, which was removed"),
        (
            "renamed:\n  old: [older]\nremoved: [old]\n",
            "older",
            "a name of old, which was removed",
        ),
    ],
)
def test_no_folder_takes_a_name_another_node_had(
    tmp_path: Path, names: str, folder: str, owner: str
) -> None:
    root = named(content_root(tmp_path), names)
    if "kmer-basics" in names:
        make_node(root, "kmer-basics")
    make_node(root, folder)
    assert rendered(root) == [f"{folder}/: CS0708 {folder} is {owner} — pick another name"]
    assert folder not in read_content(root).nodes or folder == "k-mers"


@pytest.mark.parametrize(
    "names",
    [
        "renamed:\n  a: [b]\n  b: [a]\n",  # two nodes swapping names
        "renamed:\n  a: [c]\n  b: [c]\n",
        "renamed:\n  a: [b]\nremoved: [b]\n",
    ],
)
def test_a_name_belongs_to_one_node(tmp_path: Path, names: str) -> None:
    assert any("CS0614" in line for line in rendered(named(content_root(tmp_path), names)))


@pytest.mark.parametrize(
    "names",
    [
        "- a\n",
        "",
        "rename:\n  a: [b]\n",
        "renamed: [a]\n",
        "renamed:\n  a: b\n",
        "renamed:\n  a: []\n",
        "renamed:\n  a: [a]\n",  # the same name twice running is no rename
        "renamed:\n  a: [b, b]\n",
        "renamed:\n  a: [B c]\n",
        "renamed:\n  A: [b]\n",
        "removed: a\n",
        "removed: [a, a]\n",
        "removed: [{a: b}]\n",
        "renamed: {a: [b]\n",
    ],
)
def test_a_file_it_cannot_read_is_one_problem_and_no_more(tmp_path: Path, names: str) -> None:
    root = named(content_root(tmp_path), names)
    make_node(root, "salmon")
    [said] = rendered(root)
    assert said.startswith("names.yaml")
    assert "CS0613" in said or "CS000" in said
    assert list(read_content(root).nodes) == ["salmon"]


@pytest.mark.parametrize("stray", ["notes.txt", "data/mode.yaml", "figures/old/a.yaml", "Body.md"])
def test_a_file_nothing_reads_is_refused(tmp_path: Path, stray: str) -> None:
    root = content_root(tmp_path)
    path = make_node(root, "salmon") / stray
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x\n", encoding="utf-8")
    assert rendered(root) == [
        f"salmon/: CS0707 {stray} is not read — take it out of the node's folder"
    ]


def test_a_hidden_file_and_a_readme_beside_nodes_are_let_be(tmp_path: Path) -> None:
    root = content_root(tmp_path)
    make_node(root, "algorithms/graphs")
    (root / "algorithms" / "graphs" / ".DS_Store").write_text("x")
    (root / "algorithms" / "README.md").write_text("x")
    assert rendered(root) == []


def test_a_digest_follows_the_files_not_the_folder(tmp_path: Path) -> None:
    root = content_root(tmp_path)
    folder = make_node(root, "salmon")
    first = read_content(root).digests["salmon"]
    folder.rename(root / "other")
    assert read_content(root).digests["other"] == first
    (root / "other" / "body.md").write_text("Another body.\n", encoding="utf-8")
    assert read_content(root).digests["other"] != first


def test_a_digest_tells_apart_names_texts_and_images() -> None:
    texts = {"node.yaml": "a", "body.md": "bc"}
    all_of = [
        NodeFiles(texts),
        NodeFiles({"node.yaml": "ab", "body.md": "c"}),
        NodeFiles({**texts, "exam.yaml": ""}),
        NodeFiles(texts, {"a.png": b"x"}),
        NodeFiles(texts, {"b.png": b"x"}),
    ]
    assert len({files.digest for files in all_of}) == len(all_of)
    assert NodeFiles(dict(reversed(texts.items())), {}).digest == NodeFiles(texts).digest
