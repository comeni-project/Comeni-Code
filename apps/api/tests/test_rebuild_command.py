"""manage.py rebuild_index (spec M1P6.2): the folder from --root or CODE_CONTENT_ROOT, the build's
outcome as the exit code — 0 applied, 1 refused, 2 could not start.

Reads only the part 4 fixtures, or copies of them in tmp_path (R1). Needs Compose's Postgres.
"""

import shutil
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import CommandError, call_command
from places import SALMON
from pytest_django import Settings

from code_api.content.index import rebuild_index
from code_api.content.models import IndexBuild, Node, Region
from code_schema import read_content

pytestmark = pytest.mark.django_db


def dump() -> tuple[list[Any], ...]:
    """Every row of the index, sorted: two equal dumps are the same index."""
    return (
        sorted(Region.objects.values_list("id", "name", "position")),
        sorted(Node.objects.values_list("id", "folder", "document")),
    )


def run(*args: str) -> tuple[str, str]:
    out, err = StringIO(), StringIO()
    call_command("rebuild_index", *args, stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def test_the_command_rebuilds_from_files_alone() -> None:
    out, err = run("--root", str(SALMON))
    build = IndexBuild.objects.get()
    assert out == f"Applied: 26 nodes, digest {build.digest[:12]}\n"
    assert err == ""
    from_command = dump()
    rebuild_index(SALMON)
    assert dump() == from_command


def test_the_setting_is_used_and_root_wins(settings: Settings, tmp_path: Path) -> None:
    settings.CODE_CONTENT_ROOT = SALMON
    run()
    assert Node.objects.count() == 26
    settings.CODE_CONTENT_ROOT = tmp_path / "not-there"
    run("--root", str(SALMON))
    assert IndexBuild.objects.filter(outcome=IndexBuild.Outcome.APPLIED).count() == 2


def test_the_commit_is_recorded() -> None:
    run("--root", str(SALMON), "--commit", "abc123")
    assert IndexBuild.objects.get().commit == "abc123"


def test_a_refusal_exits_1_and_changes_nothing(tmp_path: Path) -> None:
    run("--root", str(SALMON))
    before = dump()
    broken = tmp_path / "content"
    shutil.copytree(SALMON, broken)
    shutil.rmtree(broken / "statistics" / "em-algorithm")
    problems = [str(p) for p in read_content(broken).problems]
    assert problems
    err = StringIO()
    with pytest.raises(SystemExit) as caught:
        call_command("rebuild_index", "--root", str(broken), stdout=StringIO(), stderr=err)
    assert caught.value.code == 1
    assert err.getvalue().splitlines() == [f"CA0006 Refused: {len(problems)} problems", *problems]
    assert all(" CS0" in line for line in problems)
    assert dump() == before


def test_no_folder_exits_2(settings: Settings) -> None:
    run("--root", str(SALMON))
    before = dump()
    settings.CODE_CONTENT_ROOT = None
    with pytest.raises(
        CommandError, match="^CA0004 set CODE_CONTENT_ROOT or pass --root"
    ) as caught:
        run()
    assert caught.value.returncode == 2
    assert (IndexBuild.objects.count(), dump()) == (1, before)


@pytest.mark.parametrize("name", ["not-there", "a-file"])
def test_a_path_that_is_not_a_folder_exits_2(tmp_path: Path, name: str) -> None:
    (tmp_path / "a-file").write_text("not content\n")
    run("--root", str(SALMON))
    before = dump()
    path = tmp_path / name
    with pytest.raises(CommandError, match="^CA0005 .* is not a folder") as caught:
        run("--root", str(path))
    assert caught.value.returncode == 2
    assert str(path) in str(caught.value)
    assert (IndexBuild.objects.count(), dump()) == (1, before)


def test_the_command_follows_the_configured_source(settings: Settings) -> None:
    # No --root: the command is follow(configured_source()) — here the folder setting.
    settings.CODE_GITHUB_APP, settings.CODE_CONTENT_ROOT = None, SALMON
    run()
    assert IndexBuild.objects.get().outcome == "applied"


def test_the_command_lives_beside_follow() -> None:
    from django.core.management import get_commands

    assert get_commands()["rebuild_index"] == "code_api.landing"


def test_a_source_github_cannot_serve_exits_2(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The final review: a network error is "cannot start", never a traceback with refusal's code.
    from fake_github import FakeGitHub

    from code_api.landing import services as following
    from code_api.landing.services import GitHubSource

    fake = FakeGitHub(fail_with="GitHub answered 502: Bad Gateway.", fail_on="head")
    monkeypatch.setattr(following, "configured_source", lambda: GitHubSource(fake))
    monkeypatch.setattr(
        "code_api.landing.management.commands.rebuild_index.configured_source",
        lambda: GitHubSource(fake),
    )
    with pytest.raises(CommandError, match="^CA0007 GitHub answered 502") as caught:
        run()
    assert caught.value.returncode == 2


def test_a_refusal_is_said_every_time_it_is_asked_for(tmp_path: Path) -> None:
    """#614: beat skips an unchanged folder; a person who runs the command is told again."""
    (tmp_path / "node.yaml").write_text("x: 1\n")
    for _ in range(2):
        with pytest.raises(SystemExit) as stopped:
            run("--root", str(tmp_path))
        assert stopped.value.code == 1
