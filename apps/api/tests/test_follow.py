"""The index follows main (M4.7 spec, M4F.1–M4F.2). Needs Compose's Postgres."""

import shutil
import tempfile
from pathlib import Path
from typing import Any

import pytest
from django.core.cache import cache
from fake_github import FakeGitHub
from places import SALMON

from code_api.celery import beat
from code_api.content.models import IndexBuild, Node
from code_api.landing import services as follow
from code_api.landing.services import FolderSource, GitHubSource

pytestmark = pytest.mark.django_db


@pytest.fixture
def broken(tmp_path: Path) -> Path:
    copy = tmp_path / "broken"
    shutil.copytree(SALMON, copy)
    shutil.rmtree(copy / "statistics" / "em-algorithm")  # a needed node goes: refused
    return copy


def applied() -> list[str]:
    return list(
        IndexBuild.objects.filter(outcome="applied").order_by("id").values_list("commit", flat=True)
    )


def test_a_new_commit_on_main_is_indexed_with_its_commit() -> None:
    fake = FakeGitHub(main="c1", trees={"c1": SALMON})
    done = follow.follow(GitHubSource(fake))
    assert done.build is not None and done.build.commit == "c1"
    assert Node.objects.count() == 26
    assert cache.get(follow.MAIN_KEY)["head"] == "c1"


def test_following_the_same_head_again_builds_nothing() -> None:
    fake = FakeGitHub(main="c1", trees={"c1": SALMON})
    follow.follow(GitHubSource(fake))
    again = follow.follow(GitHubSource(fake))
    assert again.build is None and applied() == ["c1"]
    assert fake.calls.count("tarball") == 1


def test_a_refused_commit_leaves_the_old_index_and_is_not_retried(broken: Path) -> None:
    fake = FakeGitHub(main="c1", trees={"c1": SALMON, "c2": broken})
    follow.follow(GitHubSource(fake))
    fake.main = "c2"
    refused = follow.follow(GitHubSource(fake)).build
    assert refused is not None and refused.outcome == "refused"
    assert applied() == ["c1"] and Node.objects.count() == 26
    follow.follow(GitHubSource(fake))
    assert fake.calls.count("tarball") == 2  # c2 is not fetched again
    fake.main, fake.trees["c3"] = "c3", SALMON
    assert follow.follow(GitHubSource(fake)).build.commit == "c3"  # type: ignore[union-attr]


def test_a_build_from_another_folder_is_put_back_to_main(tmp_path: Path) -> None:
    fake = FakeGitHub(main="c1", trees={"c1": SALMON})
    follow.follow(GitHubSource(fake))
    follow.follow(FolderSource(SALMON))  # a stray manual rebuild: no commit
    assert applied() == ["c1", ""]
    back = follow.follow(GitHubSource(fake)).build
    assert back is not None and back.commit == "c1"


def test_an_unchanged_folder_writes_nothing(tmp_path: Path, broken: Path) -> None:
    """#614: a folder has no head to compare, so what it holds is compared."""
    folder = tmp_path / "content"
    shutil.copytree(SALMON, folder)
    assert follow.follow(FolderSource(folder)).build is not None
    assert follow.follow(FolderSource(folder)).build is None
    assert IndexBuild.objects.count() == 1
    # A stray file refuses without changing the digest: a new outcome, said once.
    (folder / "node.yaml").write_text("x: 1\n")
    refused = follow.follow(FolderSource(folder)).build
    assert refused is not None and refused.outcome == "refused"
    assert follow.follow(FolderSource(folder)).build is None
    # And taking it away is a change again.
    (folder / "node.yaml").unlink()
    back = follow.follow(FolderSource(folder)).build
    assert back is not None and back.outcome == "applied"
    assert follow.follow(FolderSource(folder)).build is None


def test_a_refused_head_is_tried_again_by_newer_code(broken: Path) -> None:
    """#613: the refusal was the older validator's; this one may read the commit."""
    fake = FakeGitHub(main="c1", trees={"c1": SALMON, "c2": broken})
    follow.follow(GitHubSource(fake))
    fake.main = "c2"
    follow.follow(GitHubSource(fake))  # refused
    assert follow.follow(GitHubSource(fake)).build is None
    IndexBuild.objects.filter(commit="c2").update(reader="older code")
    fake.trees["c2"] = SALMON  # what the newer code makes of it
    again = follow.follow(GitHubSource(fake)).build
    assert again is not None and (again.commit, again.outcome) == ("c2", "applied")


def test_a_new_format_with_a_refused_head_reads_the_last_good_commit(broken: Path) -> None:
    """#613: no build is readable, and main's head is refused by this code too."""
    fake = FakeGitHub(main="c1", trees={"c1": SALMON, "c2": broken})
    follow.follow(GitHubSource(fake))
    fake.main = "c2"
    follow.follow(GitHubSource(fake))  # refused
    IndexBuild.objects.update(format="an older shape", reader="older code")
    assert follow.follow(GitHubSource(fake)).build.outcome == "refused"  # type: ignore[union-attr]
    back = follow.follow(GitHubSource(fake)).build
    assert back is not None and (back.commit, back.outcome) == ("c1", "applied")


def test_a_github_error_mid_build_keeps_the_index_and_leaves_no_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from code_api.landing.services import GitHubError

    fake = FakeGitHub(main="c1", trees={"c1": SALMON})
    follow.follow(GitHubSource(fake))
    fake.main, fake.fail_with, fake.fail_on = "c2", "GitHub answered 502: Bad Gateway.", "tarball"
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    with pytest.raises(GitHubError):
        follow.follow(GitHubSource(fake))
    assert applied() == ["c1"] and list(tmp_path.iterdir()) == []


def test_the_configured_source_follows_the_settings(settings: Any, tmp_path: Path) -> None:
    settings.CODE_GITHUB_APP, settings.CODE_CONTENT_ROOT = None, None
    assert follow.configured_source() is None
    settings.CODE_CONTENT_ROOT = SALMON
    assert isinstance(follow.configured_source(), FolderSource)
    from code_api.config.landing import GitHubApp

    settings.CODE_GITHUB_APP = GitHubApp("1", "2", "k", "o/r", "http://127.0.0.1:9")
    assert isinstance(follow.configured_source(), GitHubSource)


def test_beat_follows_main_every_five_minutes(settings: Any) -> None:
    entry = beat()["studio-follow-main"]
    assert (entry["task"], entry["schedule"]) == ("code_api.landing._follow.follow_main", 300)


def test_a_folder_build_is_put_back_even_while_mains_head_is_refused(broken: Path) -> None:
    # The checkpoint review: main's head refused, then a --root build; main's last good build wins.
    fake = FakeGitHub(main="c1", trees={"c1": SALMON, "c2": broken})
    follow.follow(GitHubSource(fake))
    fake.main = "c2"
    follow.follow(GitHubSource(fake))  # refused
    follow.follow(FolderSource(SALMON))  # a stray manual build
    back = follow.follow(GitHubSource(fake)).build
    assert back is not None and (back.commit, back.outcome) == ("c1", "applied")
    assert follow.follow(GitHubSource(fake)).build is None  # and it settles


# ── The final review: main wins, and only main's own builds count as its last good one ──────────


def test_a_folder_build_with_a_commit_is_not_mains_last_good_build(broken: Path) -> None:
    fake = FakeGitHub(main="c1", trees={"c1": SALMON, "c2": broken})
    follow.follow(GitHubSource(fake))
    fake.main = "c2"
    follow.follow(GitHubSource(fake))  # refused
    follow.follow(FolderSource(SALMON, "test123"))  # rebuild_index --root … --commit test123
    back = follow.follow(GitHubSource(fake)).build
    assert back is not None and (back.commit, back.source) == ("c1", "github")


def test_a_folder_source_never_relabels_its_content_as_another_commit(broken: Path) -> None:
    fake = FakeGitHub(main="c1", trees={"c1": SALMON, "c2": broken})
    follow.follow(GitHubSource(fake))
    fake.main = "c2"
    follow.follow(GitHubSource(fake))  # c2 refused
    built = follow.follow(FolderSource(SALMON, "c2")).build  # asked for explicitly
    assert built is not None and (built.commit, built.source) == ("c2", "folder")


def test_a_fallback_commit_refused_too_is_not_fetched_every_round(broken: Path) -> None:
    fake = FakeGitHub(main="c1", trees={"c1": SALMON, "c2": broken})
    follow.follow(GitHubSource(fake))
    fake.main = "c2"
    follow.follow(GitHubSource(fake))  # c2 refused
    follow.follow(FolderSource(SALMON))  # live is now a folder build
    fake.trees["c1"] = broken  # a stricter validator now refuses c1 as well
    follow.follow(GitHubSource(fake))  # falls back to c1: refused
    fetched = fake.calls.count("tarball")
    follow.follow(GitHubSource(fake))
    follow.follow(GitHubSource(fake))
    assert fake.calls.count("tarball") == fetched


def test_a_build_of_another_format_is_built_again_and_never_read() -> None:
    """#597 part 1's review: once the classes refuse what they do not hold, an index a deploy
    left in an older shape would raise on every read until main moved. It reads as no build, and
    the follower builds it again from the same head."""
    from code_api.content import live

    fake = FakeGitHub(main="c1", trees={"c1": SALMON})
    follow.follow(GitHubSource(fake))
    IndexBuild.objects.update(format="an older shape")
    live.forget()
    assert live.current().build is None
    again = follow.follow(GitHubSource(fake))
    assert again.build is not None and again.build.commit == "c1"
    live.forget()
    assert live.current().build == again.build.pk
