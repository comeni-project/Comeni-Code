"""A released migration never changes (self-hosting part 6, L6). CI runs it, and the release does
again, since another may be out by then. A site that ran a migration never runs it again: an edit
would reach new sites only, and the two would differ for good.

It compares the code and not the layout, so a formatter's new version cannot demand what this
forbids. When it cannot ask GitHub it fails."""

import ast
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from published import every, newest

WHERE = "apps/api/src/code_api"


def changed(released: dict[str, str], now: dict[str, str]) -> list[str]:
    """What was done to each migration of the release that should not have been."""
    return [
        f"{path}: {'edited' if path in now else 'removed or renamed'}"
        for path, code in sorted(released.items())
        if path not in now or ast.dump(ast.parse(code)) != ast.dump(ast.parse(now[path]))
    ]


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def _is_migration(path: str) -> bool:
    parts = Path(path).parts
    return len(parts) > 1 and parts[-2] == "migrations" and parts[-1][:1].isdigit()


def at(commit: str) -> dict[str, str]:
    names = _git("ls-tree", "-r", "--name-only", commit, "--", WHERE).splitlines()
    return {name: _git("show", f"{commit}:{name}") for name in names if _is_migration(name)}


def here() -> dict[str, str]:
    paths = (path.as_posix() for path in sorted(Path(WHERE).glob("*/migrations/*.py")))
    return {path: Path(path).read_text(encoding="utf-8") for path in paths if _is_migration(path)}


def main() -> int:
    tag = newest(every("releases"))
    if tag is None:
        print("Nothing is released yet, so every migration may still change.")
        return 0
    # A whole clone stays whole: a depth would cut a developer's history.
    shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    _git("fetch", "--quiet", *(["--depth", "1"] if shallow else []), "origin", f"refs/tags/{tag}")
    released = at("FETCH_HEAD")
    if not released:
        print(f"::error::{tag} has no migrations under {WHERE}, so nothing was compared.")
        return 1
    wrong = changed(released, here())
    for line in wrong:
        print(f"::error::{line}, and {tag} has it. Put it back, and add a new migration.")
    print(f"{len(released)} migrations of {tag} compared.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
