"""Which release comes next, and whether this commit may be it (self-hosting part 6, L1, L3).
Prints `number=7` and `before=release-6` for the workflow; refuses unless CI passed on `main` for
this very commit."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from published import ask, every, newest, number


class Refused(Exception):
    pass


def green(commit: str) -> None:
    asked = f"actions/workflows/ci.yml/runs?head_sha={commit}&branch=main&event=push&per_page=100"
    runs = ask(asked)["workflow_runs"]
    if not any(run["conclusion"] == "success" for run in runs):
        raise Refused(
            f"CI has not passed on main for {commit}. Wait for it, or release main's newest commit:"
            " a run that a later merge cancelled never finishes."
        )


def following(commit: str) -> tuple[int, str]:
    """The next number, and the newest release's tag, blank before the first."""
    releases = [release for release in every("releases") if not release["draft"]]
    tags = every("tags")
    for tag in tags:
        if number(tag["name"]) and tag["commit"]["sha"] == commit:
            raise Refused(f"{commit} is already {tag['name']}.")
    # A tag alone counts too: its number can never be used again.
    named = [release["tag_name"] for release in releases] + [tag["name"] for tag in tags]
    return max((number(name) or 0 for name in named), default=0) + 1, newest(releases) or ""


def main() -> int:
    commit = os.environ["GITHUB_SHA"]
    try:
        green(commit)
        found, before = following(commit)
    except Refused as why:
        print(f"::error::{why}", file=sys.stderr)
        return 1
    print(f"number={found}\nbefore={before}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
