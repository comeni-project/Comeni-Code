"""No ref or key is cut from a string or built by hand, and no function is known by its name
(part 7 spec, E6: "nothing compares a function's name; no prefix is cut from a string").

An item's ref (`block/3`), a skeleton's need target (`node/tpm`) and score key (`need/s1/node/x`)
and a request's merge target (`request/…`) are read and written in one module each. Elsewhere, a
prefix tested (`startswith("block/")`), removed, or written before a value (`f"block/{at}"`,
`` `block/${at}` ``, `"block/" + at`) is a second copy of that module. So is `__name__` compared,
or handed to a call: what `provenance.remap` once did to tell edits apart.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

PREFIXES = ("block", "try", "exam", "resource", "figure", "node", "request", "stub", "need")
_P = "|".join(PREFIXES)
CUTS = [
    re.compile(rf"""(?:startswith|startsWith|removeprefix)\(\s*["'`]({_P})/"""),
    re.compile(rf"""\bf["']({_P})/\{{"""),  # f"block/{at}"
    re.compile(rf"""`({_P})/\$\{{"""),  # `block/${at}`
    re.compile(rf"""["']({_P})/["']\s*\+"""),  # "block/" + at
]
NAMED = [
    re.compile(r"__name__\s*(?:==|!=|\bin\b)"),
    re.compile(r"(?:==|!=)\s*[\w.()]*__name__"),
    re.compile(r"[(,]\s*[\w.]+\.__name__\s*[,)]"),  # remap(node, result, function.__name__, …)
]


@dataclass(frozen=True)
class Cut:
    path: Path
    line: int
    text: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.text.strip()}"


MAIN = re.compile(r"""^if __name__ == ["']__main__["']:""")  # a module's name, run as a script


def cuts(path: Path, root: Path) -> Iterator[Cut]:
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        if MAIN.match(line):
            continue
        if any(pattern.search(line) for pattern in (*CUTS, *NAMED)):
            yield Cut(path.relative_to(root), number, line)
