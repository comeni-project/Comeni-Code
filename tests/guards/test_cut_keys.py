"""No ref or key is cut or built outside its module, and no function is known by its name."""

from pathlib import Path

from places import REPO

from guards.cut_keys import cuts

HOMES = {
    "packages/code-schema/src/code_schema/refs.py",
    "apps/api/src/code_api/requests/targets.py",
    "apps/web/src/studio/shared/refs.ts",
}


def sources(root: Path) -> list[Path]:
    python = [*(root / "packages").glob("*/src/**/*.py"), *(root / "apps/api/src").rglob("*.py")]
    web = [
        path
        for path in (root / "apps/web/src").rglob("*.ts*")
        if not path.name.endswith((".test.ts", ".test.tsx", ".fixture.ts"))
        and path.name not in ("schema.ts", "vocabulary.ts")  # generated
    ]
    return [path for path in (*python, *web) if "migrations" not in path.parts]


def found(root: Path) -> list[str]:
    return [
        str(cut)
        for path in sources(root)
        if str(path.relative_to(root)) not in HOMES
        for cut in cuts(path, root)
    ]


def test_no_key_is_cut_or_built_outside_its_module() -> None:
    assert found(REPO) == []


def test_every_home_is_a_file() -> None:
    """A home that moved would let its cuts through elsewhere and excuse nothing."""
    assert [home for home in sorted(HOMES) if not (REPO / home).is_file()] == []
