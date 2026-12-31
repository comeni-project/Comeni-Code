"""The check that a released migration never changes (self-hosting part 6, L6), over a repository
and a GitHub of its own."""

import json
import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from places import REPO

SCRIPT = REPO / "ops" / "release" / "migrations.py"
APP = "apps/api/src/code_api/drafts/migrations"
OLD = "from django.db import migrations\n\noperations = [1, 2]\n"


class GitHub:
    """Answers `releases` with what a test gives it; None is a server that fails."""

    def __init__(self) -> None:
        self.releases: list[dict[str, Any]] | None = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(500 if outer.releases is None else 200)
                self.end_headers()
                self.wfile.write(json.dumps(outer.releases).encode())

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def github() -> Iterator[GitHub]:
    fake = GitHub()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


def git(where: Path, *args: str) -> None:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *who, *args], cwd=where, check=True, capture_output=True)


def release(name: str, **more: Any) -> dict[str, Any]:
    return {"tag_name": name, "draft": False, "prerelease": True, **more}


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """A shallow clone without tags, as CI's checkout is, of a repository that released once and
    has since moved on."""
    origin = tmp_path / "origin"
    (origin / APP).mkdir(parents=True)
    git(origin, "init", "-q", "-b", "main")
    (origin / APP / "__init__.py").write_text("")
    (origin / APP / "0001_initial.py").write_text(OLD)
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "one")
    git(origin, "tag", "release-10")
    (origin / "README").write_text("later")
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "two")
    git(tmp_path, "clone", "-q", "--depth", "1", "--no-tags", origin.as_uri(), "clone")
    return tmp_path / "clone"


def check(clone: Path, github: GitHub) -> tuple[int, str]:
    env = os.environ | {"GITHUB_API_URL": github.url, "GITHUB_REPOSITORY": "o/r"}
    env.pop("GH_TOKEN", None)
    done = subprocess.run(
        [sys.executable, str(SCRIPT)], cwd=clone, env=env, capture_output=True, text=True
    )
    return done.returncode, done.stdout + done.stderr


def test_an_untouched_and_a_new_migration_pass(clone: Path, github: GitHub) -> None:
    github.releases = [release("release-10")]
    (clone / APP / "0002_more.py").write_text(OLD)
    assert check(clone, github) == (0, "1 migrations of release-10 compared.\n")


def test_a_new_layout_passes(clone: Path, github: GitHub) -> None:
    github.releases = [release("release-10")]
    (clone / APP / "0001_initial.py").write_text(OLD.replace("[1, 2]", "[\n    1,\n    2,\n]"))
    assert check(clone, github)[0] == 0


@pytest.mark.parametrize(
    ("step", "said"),
    [
        (lambda one: one.write_text(OLD.replace("2", "3")), "edited"),
        (lambda one: one.unlink(), "removed or renamed"),
        (lambda one: one.rename(one.with_name("0001_first.py")), "removed or renamed"),
    ],
)
def test_a_changed_one_is_refused(clone: Path, github: GitHub, step: Any, said: str) -> None:
    github.releases = [release("release-10")]
    step(clone / APP / "0001_initial.py")
    code, out = check(clone, github)
    assert code == 1 and f"0001_initial.py: {said}, and release-10 has it" in out


def test_the_highest_number_is_the_newest(clone: Path, github: GitHub) -> None:
    github.releases = [
        release("release-9"),
        release("release-10"),
        release("release-11", draft=True),
        release("v99"),
    ]
    assert "release-10 compared" in check(clone, github)[1]


def test_before_the_first_release_all_may_change(clone: Path, github: GitHub) -> None:
    code, out = check(clone, github)
    assert code == 0 and "Nothing is released yet" in out


def test_no_answer_is_no_pass(clone: Path, github: GitHub) -> None:
    github.releases = None
    assert check(clone, github)[0] != 0


def test_a_release_whose_migrations_moved_is_no_pass(clone: Path, github: GitHub) -> None:
    git(clone.parent / "origin", "rm", "-rq", APP)
    git(clone.parent / "origin", "commit", "-qm", "gone")
    git(clone.parent / "origin", "tag", "release-11")
    github.releases = [release("release-11")]
    code, out = check(clone, github)
    assert code == 1 and "nothing was compared" in out


def test_it_sees_every_migration_there_is(monkeypatch: pytest.MonkeyPatch) -> None:
    import migrations

    monkeypatch.chdir(REPO)
    found = set(migrations.here())
    assert found == {
        path.relative_to(REPO).as_posix()
        for path in (REPO / "apps/api/src").rglob("migrations/0*.py")
    }
    assert found
