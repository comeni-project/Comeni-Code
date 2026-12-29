"""No figure check or derivation is written in the browser (part 8 spec, K6).

The server checks a figure and works out what it derives; the composer asks it by a dry run. Before
part 8 the web held a second copy, about 1,500 lines (`validate.ts`, `kits.ts`, `read.ts`, five
derivations), kept in step with Python by a fixture. This finds a copy coming back: a JSON Schema
validator, a kit's checks or derivation, or the schemas as data, anywhere the app's code is.
"""

import re
from pathlib import Path

from places import REPO

FOUND = [
    re.compile(r"\bfunction validate\s*\("),  # a JSON Schema validator
    re.compile(r"\b(figureFindings|readFigure|fieldsFindings)\b"),  # a figure's checks
    re.compile(r"\bexport (function|const) derive\b"),  # a kit's derivation
    re.compile(r"\b(TASK_)?SCHEMAS\b"),  # the schemas as data, to check against
]
# Tokens are validated at build time; that is not a figure's check.
ELSEWHERE = {"apps/web/src/styles/renderTokens.ts"}


def found(root: Path) -> list[str]:
    web = root / "apps/web/src"
    return [
        f"{path.relative_to(root)}:{number}: {line.strip()}"
        for path in sorted(web.rglob("*.ts*"))
        if not path.name.endswith((".test.ts", ".test.tsx"))
        and str(path.relative_to(root)) not in ELSEWHERE
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if any(pattern.search(line) for pattern in FOUND)
    ]


def test_the_browser_neither_checks_nor_derives_a_figure() -> None:
    assert found(REPO) == []


def test_the_guard_sees_a_check_come_back(tmp_path: Path) -> None:
    """Planted (part 7, G1): a derivation and a validator written in the browser again."""
    (tmp_path / "apps/web/src").mkdir(parents=True)
    (tmp_path / "apps/web/src/kit.ts").write_text(
        "export function derive(data) {}\nfunction validate(schema, data) {}\n"
    )
    assert len(found(tmp_path)) == 2
