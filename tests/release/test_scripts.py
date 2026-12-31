"""The release's scripts, with stand-ins for GitHub, `gh` and `docker` (self-hosting part 6, L1, L3
to L5). The rehearsal runs the real ones."""

import json
import os
import shutil
import subprocess
import sys
import tarfile
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fake_releases import GitHub
from pack import pack
from places import REPO

RELEASE = REPO / "ops" / "release"
COMMIT, OTHER = "a" * 40, "b" * 40
CI = "actions/workflows/ci.yml/runs"


def run(command: list[str], where: Path, **env: str) -> tuple[int, str]:
    base = {key: value for key, value in os.environ.items() if key != "GH_TOKEN"}
    done = subprocess.run(command, cwd=where, env=base | env, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


# ── The next number ──────────────────────────────────────────────────────────────────────────────


def following(github: GitHub) -> tuple[int, str]:
    command = [sys.executable, str(RELEASE / "next.py")]
    return run(command, REPO, **github.env, GITHUB_SHA=COMMIT)


def tag(name: str, commit: str = OTHER) -> dict[str, Any]:
    return {"name": name, "commit": {"sha": commit}}


def release(name: str, draft: bool = False) -> dict[str, Any]:
    return {"tag_name": name, "draft": draft}


@pytest.fixture
def green(github: GitHub) -> GitHub:
    runs = [{"conclusion": "cancelled"}, {"conclusion": "success"}]
    github.answers[CI] = {"workflow_runs": runs}
    return github


@pytest.mark.parametrize(
    ("releases", "tags", "said"),
    [
        ([], [], "number=1\nbefore=\n"),
        (["release-9", "release-10"], ["release-9", "release-10"], "number=11\nbefore=release-10"),
        (["release-1"], ["release-1", "v3", "release-x"], "number=2\nbefore=release-1\n"),
        # Its release was deleted, and GitHub never gives a number twice.
        (["release-1"], ["release-1", "release-2"], "number=3\nbefore=release-1\n"),
    ],
)
def test_the_next_number(green: GitHub, releases: list[str], tags: list[str], said: str) -> None:
    green.answers |= {"releases": [release(name) for name in releases]}
    green.answers |= {"tags": [tag(name) for name in tags]}
    code, out = following(green)
    assert code == 0 and said in out


def test_a_draft_is_no_release(green: GitHub) -> None:
    green.answers["releases"] = [release("release-1", draft=True)]
    assert "number=1\nbefore=\n" in following(green)[1]


@pytest.mark.parametrize("ends", [["failure"], ["cancelled", None], []])
def test_only_a_commit_ci_passed_on(github: GitHub, ends: list[str | None]) -> None:
    github.answers[CI] = {"workflow_runs": [{"conclusion": end} for end in ends]}
    code, out = following(github)
    assert code == 1 and "CI has not passed on main" in out
    assert f"{CI}?head_sha={COMMIT}&branch=main&event=push" in github.asked[0]


def test_a_commit_is_released_once(green: GitHub) -> None:
    green.answers["tags"] = [tag("release-1", COMMIT)]
    code, out = following(green)
    assert code == 1 and "already release-1" in out


# ── Making the release ───────────────────────────────────────────────────────────────────────────

DOCKER = """#!/usr/bin/env python3
import os, shutil, sys
args = sys.argv[1:]
open("docker.log", "a").write(" ".join(args) + "\\n")
if "pull" in args and os.environ.get("PRIVATE"):
    sys.exit("denied")
if args[0] == "save":
    shutil.copy(("web" if "-web@" in args[1] else "api") + ".tar", args[args.index("-o") + 1])
"""
GH = """#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
open("gh.log", "a").write(repr(args) + "\\n")
if args[0] == "api" and "/commits/" in args[1]:
    print(os.environ.get("TAG_AT", os.environ["COMMIT"]))
elif args[0] == "api" and "/releases/tags/" in args[1]:
    print(os.environ.get("IMMUTABLE", "true"))
elif args[0] == "api" and "--paginate" in args:
    print("77" if ".id" in args[-1] else os.environ.get("OUT", "release-6"))
elif args[0] == "release" and args[1] == os.environ.get("REFUSES"):
    sys.exit("HTTP 404")
"""


def saved(path: Path, config: str) -> None:
    text = json.dumps([{"Config": f"blobs/sha256/{config}"}]).encode()
    entry = tarfile.TarInfo("manifest.json")
    entry.size = len(text)
    with tarfile.open(path, "w") as archive:
        archive.addfile(entry, BytesIO(text))


@pytest.fixture
def built(tmp_path: Path) -> Path:
    """Where *Release* runs: what the two jobs before it left, and the stand-ins on the path."""
    for folder in ("ops", "apps"):
        (tmp_path / folder).symlink_to(REPO / folder)
    for name, text in (("docker", DOCKER), ("gh", GH)):
        (tmp_path / "bin").mkdir(exist_ok=True)
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    saved(tmp_path / "api.tar", "1" * 64)
    saved(tmp_path / "web.tar", "2" * 64)
    (tmp_path / "release").mkdir()
    (tmp_path / "release/contents").write_text(
        f"comeni-code-api {'1' * 64}\ncomeni-code-web {'2' * 64}\n"
    )
    (tmp_path / "release/others").write_text(
        f"postgres postgres:18@sha256:{'5' * 64}\nredis redis:8@sha256:{'6' * 64}\n"
    )
    (tmp_path / "pushed").mkdir()
    (tmp_path / "pushed/fingerprints").write_text(
        "".join(
            f"comeni-code-{one} ghcr.io/x/comeni-code-{one}@sha256:{digit * 64}\n"
            for one, digit in (("api", "3"), ("web", "4"))
        )
    )
    archive(tmp_path, "3", "4")
    return tmp_path


def archive(where: Path, api: str, web: str) -> None:
    """The one that was installed, around the images of these fingerprints."""
    one, two = (
        f"ghcr.io/x/comeni-code-{n}@sha256:{d * 64}" for n, d in (("api", api), ("web", web))
    )
    (where / "comeni-code-site.tar.gz").write_bytes(pack(one, two, b"lessons"))


def test_a_release_installs_the_archive_it_publishes(built: Path) -> None:
    (built / "ops").unlink()
    shutil.copytree(REPO / "ops", built / "ops")
    check = built / "ops/site/check.sh"
    check.write_text('#!/bin/sh\ncp "$1" tried.tar.gz\nexit ${CHECK:-0}\n')
    (built / "release/content.tar.gz").write_bytes(b"lessons")
    (built / "comeni-code-site.tar.gz").unlink()
    path = f"{built / 'bin'}:{os.environ['PATH']}"
    code, out = run(["ops/release/install.sh"], built, NUMBER="7", PATH=path)
    assert code == 0, out
    with tarfile.open(built / "tried.tar.gz") as tried:
        compose = tried.extractfile("comeni-code-site/compose.yaml")
        assert compose is not None and compose.read().count(b"image: ghcr.io/x/") == 2
    assert run(["ops/release/install.sh"], built, NUMBER="7", PATH=path, CHECK="1")[0] == 1


def test_nothing_is_built_without_published_lessons(built: Path) -> None:
    (built / "bin/curl").write_text('#!/bin/sh\necho "$@" > curl.log\nexit 22\n')
    (built / "bin/curl").chmod(0o755)
    path = f"{built / 'bin'}:{os.environ['PATH']}"
    code, out = run(["ops/release/build.sh"], built, NUMBER="7", PATH=path)
    assert code == 1 and "No published lessons at https://github.com/" in out
    assert "comeni-code-content.tar.gz" in (built / "curl.log").read_text()
    assert not (built / "docker.log").exists()


def publish(built: Path, **env: str) -> tuple[int, str]:
    settings = {
        "NUMBER": "7",
        "BEFORE": "release-6",
        "COMMIT": COMMIT,
        "NOTES": "Said $(touch pwned) `by` a person",
        "GITHUB_REPOSITORY": "o/r",
        "PATH": f"{built / 'bin'}:{os.environ['PATH']}",
    }
    return run([str(RELEASE / "publish.sh")], built, **(settings | env))


def created(built: Path) -> str:
    calls = (built / "gh.log").read_text().splitlines() if (built / "gh.log").exists() else []
    return next((call for call in calls if "'create'" in call), "")


def test_a_release_names_its_images_and_sits_on_what_was_built(built: Path) -> None:
    code, out = publish(built)
    assert code == 0, out
    assert (built / "release.yaml").read_text() == (
        f"number: 7\ncommit: {COMMIT}\nimages:\n"
        f"  api: ghcr.io/x/comeni-code-api@sha256:{'3' * 64}\n"
        f"  web: ghcr.io/x/comeni-code-web@sha256:{'4' * 64}\n"
        f"  postgres: postgres:18@sha256:{'5' * 64}\n"
        f"  redis: redis:8@sha256:{'6' * 64}\n"
    )
    call = created(built)
    assert "'release.yaml', 'comeni-code-site.tar.gz'" in call
    assert f"'--target', '{COMMIT}'" in call and "'--prerelease'" in call and "'--draft'" in call
    assert "'--generate-notes', '--notes-start-tag', 'release-6'" in call
    assert "'DELETE', 'repos/o/r/releases/77'" in (built / "gh.log").read_text()
    assert (built / "notes.md").read_text() == "Said $(touch pwned) `by` a person\n"
    assert not (built / "pwned").exists()
    pulls = [line for line in (built / "docker.log").read_text().splitlines() if " pull " in line]
    assert len(pulls) == 2 and all(line.startswith("--config ") for line in pulls)


def test_the_first_release_has_only_what_was_typed(built: Path) -> None:
    assert publish(built, NUMBER="1", BEFORE="")[0] == 0
    assert "--generate-notes" not in created(built)


@pytest.mark.parametrize(
    ("env", "said"),
    [
        ({"PRIVATE": "1"}, "Make the package public"),
        ({"COMMIT": "main"}, "in full"),
        ({"OUT": "release-6\nrelease-7"}, "already published"),
    ],
)
def test_nothing_is_made_when_it_cannot_be_had(built: Path, env: dict[str, str], said: str) -> None:
    code, out = publish(built, **env)
    assert code == 1 and said in out and not created(built)


def test_nothing_is_made_when_another_archive_was_tried(built: Path) -> None:
    archive(built, "3", "9")
    code, out = publish(built)
    assert code == 1 and "does not name" in out and not created(built)


def test_nothing_is_made_of_an_image_that_was_not_checked(built: Path) -> None:
    saved(built / "web.tar", "9" * 64)
    code, out = publish(built)
    assert code == 1 and "what was checked is" in out and not created(built)


@pytest.mark.parametrize(
    ("env", "said"),
    [
        ({"TAG_AT": OTHER}, "was built"),
        ({"IMMUTABLE": "false"}, "turn immutable releases on"),
        ({"REFUSES": "create"}, "press the button again"),
        ({"REFUSES": "edit"}, "press the button again"),
    ],
)
def test_what_github_did_is_looked_at(built: Path, env: dict[str, str], said: str) -> None:
    code, out = publish(built, **env)
    assert code == 1 and said in out


def test_an_old_run_does_not_push_over_a_release(built: Path) -> None:
    env = {"NUMBER": "7", "OUT": "release-7", "GITHUB_REPOSITORY": "o/r"}
    path = f"{built / 'bin'}:{os.environ['PATH']}"
    code, out = run([str(RELEASE / "push.sh")], built, **env, PATH=path)
    assert code == 1 and "already published" in out and not (built / "docker.log").exists()


def test_the_migrations_are_compared_again_before_a_build() -> None:
    text = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert text.index("ops/release/migrations.py") < text.index("ops/release/build.sh")


def test_no_job_that_runs_our_code_can_publish() -> None:
    import yaml

    flow = yaml.safe_load((REPO / ".github/workflows/release.yml").read_text(encoding="utf-8"))
    jobs = flow["jobs"]
    may = {
        name: {k for k, v in job["permissions"].items() if v == "write"}
        for name, job in jobs.items()
    }
    assert may == {
        "build": set(),
        "push": {"packages"},
        "install": set(),
        "release": {"contents"},
    }
    assert flow["permissions"] == {"contents": "read"} and set(flow[True]) == {"workflow_dispatch"}
    for name in ("push", "release"):
        steps = " ".join(step.get("run", "") for step in jobs[name]["steps"])
        assert not any(word in steps for word in ("build", "npm", "uv ", "stack-check"))
    typed = [step.get("run", "") for job in jobs.values() for step in job["steps"]]
    assert not any("${{" in line for line in typed)  # what a person typed is never script
