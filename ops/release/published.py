"""What GitHub has published here (self-hosting part 6). Standard library only: CI runs these files
with nothing installed."""

import json
import os
import re
import urllib.request
from typing import Any

REPOSITORY = os.environ.get("GITHUB_REPOSITORY") or "comeni-project/Comeni-Code"


def ask(path: str) -> Any:
    """GitHub's answer to `path` of this repository; raises when there is none."""
    api = os.environ.get("GITHUB_API_URL") or "https://api.github.com"
    request = urllib.request.Request(f"{api}/repos/{REPOSITORY}/{path}")
    request.add_header("Accept", "application/vnd.github+json")
    if token := os.environ.get("GH_TOKEN"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def every(path: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for page in range(1, 1000):
        some = ask(f"{path}?per_page=100&page={page}")
        found += some
        if len(some) < 100:
            break
    return found


def number(tag: str) -> int | None:
    """7 for `release-7`; None for any other tag."""
    named = re.fullmatch(r"release-([1-9][0-9]{0,8})", tag)
    return int(named[1]) if named else None


def newest(releases: list[dict[str, Any]]) -> str | None:
    """The tag of the highest number published: a pre-release counts, a draft does not."""
    out = [release["tag_name"] for release in releases if not release["draft"]]
    return max((tag for tag in out if number(tag)), key=lambda tag: number(tag) or 0, default=None)
