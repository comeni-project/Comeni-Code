"""A change to the content against what was there before (self-hosting part 3, I4)."""

import shutil
from pathlib import Path

import pytest
from schema.content_helpers import content_root, make_asked_node

from code_schema.cli import main
from code_schema.content import read_content
from code_schema.history import history_problems


@pytest.fixture
def before(tmp_path: Path) -> Path:
    root = tmp_path / "before"
    root.mkdir()
    content_root(root)
    for name in ("k-mers", "salmon", "kmer-basics"):
        make_asked_node(root, name)
    (root / "kmer-basics").rename(root / "reads-two")
    (root / "names.yaml").write_text(
        "renamed:\n  reads: [reads-two]\nremoved: [old]\n", encoding="utf-8"
    )
    return root


@pytest.fixture
def after(before: Path, tmp_path: Path) -> Path:
    return shutil.copytree(before, tmp_path / "after")


def names(root: Path, text: str) -> None:
    (root / "names.yaml").write_text(text, encoding="utf-8")


def said(before: Path, after: Path) -> list[str]:
    now = read_content(after)
    assert [str(p) for p in now.problems] == []
    return [str(p) for p in history_problems(read_content(before), now)]


def test_nothing_changed_and_a_node_added_are_fine(before: Path, after: Path) -> None:
    make_asked_node(after, "new")
    assert said(before, after) == []


def test_a_rename_a_move_and_a_removal_are_fine_when_written_down(
    before: Path, after: Path
) -> None:
    (after / "algorithms").mkdir()
    (after / "k-mers").rename(after / "algorithms" / "words")
    (after / "reads-two").rename(after / "reads-three")
    shutil.rmtree(after / "salmon")
    names(
        after,
        "renamed:\n  k-mers: [words]\n  reads: [reads-two, reads-three]\nremoved: [old, salmon]\n",
    )
    assert said(before, after) == []


def test_a_renamed_node_may_be_removed_and_its_names_stay(before: Path, after: Path) -> None:
    shutil.rmtree(after / "reads-two")
    names(after, "renamed:\n  reads: [reads-two]\nremoved: [old, reads]\n")
    assert said(before, after) == []


def test_an_id_gone_without_a_word_is_refused(before: Path, after: Path) -> None:
    shutil.rmtree(after / "k-mers")
    assert said(before, after) == [
        "names.yaml: CS0709 k-mers is gone — list it under `removed`, or, if it was renamed, its "
        "new name under `renamed`"
    ]


def test_a_rename_not_written_down_says_the_line_to_add(before: Path, after: Path) -> None:
    (after / "k-mers").rename(after / "words")
    assert said(before, after) == [
        "names.yaml: CS0709 k-mers is gone — if words is it renamed, add `k-mers: [words]` under "
        "`renamed`; else list it under `removed`"
    ]


@pytest.mark.parametrize(
    "now", ["removed: [old]\n", "renamed:\n  reads: [reads-one, reads-two]\nremoved: [old]\n"]
)
def test_a_name_never_leaves_the_list(before: Path, after: Path, now: str) -> None:
    names(after, now)
    assert any("CS0616 its names were [reads-two]" in line for line in said(before, after))


def test_a_removed_id_leaves_the_list_only_as_a_node(before: Path, after: Path) -> None:
    names(after, "renamed:\n  reads: [reads-two]\n")
    assert [line.split()[1] for line in said(before, after)] == ["CS0709"]
    make_asked_node(after, "old")
    assert said(before, after) == []


def test_the_command_compares_with_since(
    before: Path, after: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["validate", str(after), "--since", str(before)]) == 0
    shutil.rmtree(after / "k-mers")
    assert main(["validate", str(after)]) == 0
    assert main(["validate", str(after), "--since", str(before), "--format", "github"]) == 1
    out = capsys.readouterr().out
    assert "::error file=names.yaml,title=CS0709::" in out
    assert "1 problem outside the nodes (2 nodes)" in out
    assert main(["validate", str(after), "--since", str(before / "nowhere")]) == 2


BROKEN = [
    "renamed:\n  reads: reads-two\n",
    "renamed:\n  reads: [salmon]\n  k-mers: [salmon]\n",
    "<<<<",
]


@pytest.mark.parametrize("text", BROKEN, ids=["shape", "two owners", "conflict"])
def test_a_list_broken_on_main_can_be_mended(before: Path, after: Path, text: str) -> None:
    """main takes only what this check passes, so refusing every mend would lock it for good."""
    names(before, text)
    assert said(before, after) == [
        "names.yaml: CS0710 the file could not be read before this change, so nothing was compared"
    ]
    assert history_problems(read_content(before), read_content(after))[0].refuses is False


@pytest.mark.parametrize("text", BROKEN, ids=["shape", "two owners", "conflict"])
def test_a_list_broken_by_the_change_is_said_once(before: Path, after: Path, text: str) -> None:
    names(after, text)
    assert history_problems(read_content(before), read_content(after)) == []
