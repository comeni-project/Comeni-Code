"""The API image's notices: every Python package it carries, its licence and where its text is
(self-hosting part 6, L8). Run in the image's build, by the Python that has the packages:

    python ops/release/notices.py LICENSE NOTICES

It writes nothing and fails when a package's licence is unclear, not accepted, or has no text."""

import json
import re
import sys
from dataclasses import dataclass
from importlib.metadata import Distribution, distributions
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
_A_TEXT = re.compile(r"licen[cs]e|copying|notice", re.IGNORECASE)
_CODE = {".py", ".pyi", ".pyc", ".so"}  # a module called `license.py` is no licence


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    says: str  # its licence, in its own words
    texts: tuple[str, ...]  # where its texts are, the empty ones left out


def read(found: Distribution) -> Package:
    meta = found.metadata
    kinds = [kind for kind in meta.get_all("Classifier") or [] if kind.startswith("License")]
    says = (
        meta.get("License-Expression")
        or (meta.get("License") or "").strip().split("\n")[0]
        or " AND ".join(kind.split("::")[-1].strip() for kind in kinds)
    )
    paths = [Path(str(found.locate_file(file))) for file in found.files or []]
    named = [p for p in paths if _A_TEXT.search(p.name) and p.suffix not in _CODE]
    texts = [p for p in named if p.is_file() and p.stat().st_size]
    return Package(meta["Name"], found.version, says, tuple(sorted(map(str, texts))))


def notices(packages: list[Package], rules: dict[str, Any], ours: Path) -> str:
    """The file's text; raises ValueError naming every package that cannot be sent on."""
    wrong: list[str] = []
    lines: list[str] = []
    by_hand = {each["package"]: each for each in rules["byHand"]["python"]}
    beside = rules["byHand"]["pythonBeside"]
    for package in sorted(packages, key=lambda package: package.name.lower()):
        own = rules["packages"].get(package.name)
        licence = own or rules["said"].get(package.says, package.says)
        given = by_hand.pop(package.name, None)
        if licence not in rules["accepted"]:
            wrong.append(f"{package.name}: its licence is {package.says!r}, which nobody accepted")
        if given is None and not package.texts:
            wrong.append(f"{package.name}: it has no licence text")
        if given is not None and package.texts:
            wrong.append(f"{package.name}: it has a text of its own now; take it out of byHand")
        lines.append(f"\n{package.name} {package.version}: {licence}")
        lines += [f"  {text}" for text in package.texts]
        if given is not None:
            lines.append(_text(given, ours))
    names = {package.name for package in packages}
    wrong += [f"{name}: byHand names it, and it is not here" for name in by_hand]
    wrong += [f"{name}: `packages` names it" for name in rules["packages"] if name not in names]
    for each in beside:
        if each["package"] not in names:
            wrong.append(f"{each['what']}: {each['package']} is not here")
        lines.append(f"\n{each['what']}: {each['licence']}")
        lines.append(_text(each, ours))
    if wrong:
        raise ValueError("\n".join(wrong))
    return "\n".join(lines) + "\n"


def _text(given: dict[str, str], ours: Path) -> str:
    """A text kept here; the Apache licence's is our own LICENSE."""
    path = ours if given["text"] == "LICENSE" else HERE / given["text"]
    return path.read_text(encoding="utf-8").strip()


HEAD = """Comeni Code is under the Apache License 2.0 (LICENSE, beside this file).
It is sent with the software below, each under its own licence. A path is in this image.
The LGPL's text adds to the GPL's, which is at /usr/share/common-licenses/GPL-3.

== Python packages ==
"""


def main(ours: str, to: str) -> int:
    rules = json.loads((HERE / "licences.json").read_text(encoding="utf-8"))
    found = [read(each) for each in distributions()]
    others = [package for package in found if not package.name.startswith("code-")]
    try:
        text = notices(others, rules, Path(ours))
    except ValueError as wrong:
        print(f"These cannot be sent on (ops/release/licences.json):\n{wrong}", file=sys.stderr)
        return 1
    Path(to).write_text(HEAD + text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
