"""Every cache key the web app makes is made in `apps/web/src/api/queries.ts` (spec M4R.5, #508).

A key written inline in a page is a second name for a question, which another page then
invalidates by a literal that drifts. This reads the source as text: a key is an array literal
passed as `queryKey:` or to `setQueryData`/`getQueryData`. Tests may build keys of their own.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "apps/web/src"
HOME = SOURCE / "api/queries.ts"
_INLINE = re.compile(r"queryKey:\s*\[|(?:set|get)QueryData\(\s*\[")


def inline_keys(source: Path) -> list[str]:
    found = []
    for path in sorted(source.rglob("*.ts*")):
        if path == HOME or ".test." in path.name or path.name == "test-kit.tsx":
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if _INLINE.search(line):
                found.append(f"{path.relative_to(source)}:{number}")
    return found


def test_no_page_makes_its_own_query_key() -> None:
    assert inline_keys(SOURCE) == []


def test_the_check_sees_an_inline_key(tmp_path: Path) -> None:
    (tmp_path / "Page.tsx").write_text('useQuery({ queryKey: ["mine"], queryFn });\n')
    (tmp_path / "Other.ts").write_text('client.setQueryData(["mine"], value);\n')
    assert len(inline_keys(tmp_path)) == 2
