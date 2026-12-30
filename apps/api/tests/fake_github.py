"""A fake of the GitHub API behind Studio's client (M4.6 spec, M4L.7): commits, branches and pull
requests in memory. Tests set `files` on `main`, then read what a landing made."""

import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from places import SALMON

from code_api.landing.services import GitHubError, Pull, PullState


@dataclass
class FakeGitHub:
    files: dict[str, str] = field(default_factory=dict)  # main's files, by path
    main: str = "main-0"
    changed: set[str] = field(default_factory=set)  # node.yaml and body.md edited on main
    fail_with: str | None = None
    fail_on: str | None = None  # the one method that fails, when set with fail_with
    explode_on: str | None = None  # a method that raises something other than GitHubError
    pull_anyway: bool = False  # open_pull makes the pull request even when it then fails
    # Run just before a method's step: how a test lets something happen mid-landing.
    before: dict[str, Callable[[], None]] = field(default_factory=dict)
    commits: dict[str, tuple[str, dict[str, str | bytes | None], str]] = field(default_factory=dict)
    branches: dict[str, str] = field(default_factory=dict)
    pulls: dict[int, tuple[str, str, str]] = field(default_factory=dict)  # branch, title, body
    auto_merged: set[int] = field(default_factory=set)
    merged: set[int] = field(default_factory=set)
    checks: dict[int, tuple[tuple[str, str], ...]] = field(default_factory=dict)
    conflicts: set[int] = field(default_factory=set)
    closed: set[int] = field(default_factory=set)
    calls: list[str] = field(default_factory=list)
    trees: dict[str, Path] = field(default_factory=dict)  # a commit's content; else Salmon
    ancestry: set[tuple[str, str]] = field(default_factory=set)  # (ancestor, commit) besides ==

    def _step(self, name: str) -> None:
        self.calls.append(name)
        if name in self.before:
            self.before.pop(name)()
        if self.explode_on == name:
            raise RuntimeError(f"{name} exploded")
        if self.fail_with is not None and self.fail_on in (None, name):
            raise GitHubError(self.fail_with)

    def head(self) -> str:
        self._step("head")
        return self.main

    def commit(self, *, parent: str, files: dict[str, str | bytes | None], message: str) -> str:
        self._step("commit")
        for path, text in files.items():
            if text is None and path not in self.files:
                raise GitHubError(f"GitHub answered 422: {path} is not in the tree.")
        sha = f"commit-{len(self.commits) + 1}"
        self.commits[sha] = (parent, dict(files), message)
        return sha

    def branch(self, name: str, sha: str) -> None:
        self._step("branch")
        if name in self.branches:
            raise GitHubError("GitHub answered 422: Reference already exists.")
        self.branches[name] = sha

    def delete_branch(self, name: str) -> None:
        self._step("delete_branch")
        self.branches.pop(name, None)

    def open_pull(self, *, branch: str, title: str, body: str) -> Pull:
        number = len(self.pulls) + 1
        if self.pull_anyway:
            self.pulls[number] = (branch, title, body)
        self._step("open_pull")
        self.pulls[number] = (branch, title, body)
        return Pull(number=number, url=f"https://github.test/pull/{number}", node_id=f"PR_{number}")

    def auto_merge(self, pull: Pull) -> None:
        self._step("auto_merge")
        self.auto_merged.add(pull.number)

    def pull_state(self, number: int) -> PullState:
        self._step("pull_state")
        return PullState(
            merged=number in self.merged,
            closed=number in self.closed and number not in self.merged,
            conflict=number in self.conflicts,
            failed=self.checks.get(number, ()),
            merge_commit=f"merge-{number}" if number in self.merged else "",
        )

    def close_pull(self, number: int) -> None:
        self._step("close_pull")
        self.closed.add(number)

    def find_pull(self, branch: str) -> Pull | None:
        self._step("find_pull")
        for number, (head, _, _) in self.pulls.items():
            if head == branch and number not in self.closed:
                return Pull(
                    number=number, url=f"https://github.test/pull/{number}", node_id=f"PR_{number}"
                )
        return None

    def tarball(self, commit: str, into: Path) -> Path:
        self._step("tarball")
        root = into / f"repo-{commit}"
        shutil.copytree(self.trees.get(commit, SALMON), root)
        for path in self.changed:
            text = (root / path).read_text(encoding="utf-8")
            edited = re.sub(r"(?m)^minutes: ", "minutes: 1", text)
            (root / path).write_text(edited if edited != text else f"{text}\nMore.\n")
        return root

    def contains(self, ancestor: str, commit: str) -> bool:
        self._step("contains")
        return ancestor == commit or (ancestor, commit) in self.ancestry
