"""What the API image may send on (self-hosting part 6, L8)."""

import json
from pathlib import Path
from typing import Any

import pytest
from notices import Package, notices, read
from places import REPO

RULES: dict[str, Any] = {
    "accepted": ["MIT", "Apache-2.0"],
    "said": {"MIT License": "MIT"},
    "packages": {},
    "byHand": {"python": [], "pythonBeside": []},
}
OURS = REPO / "LICENSE"
GOOD = Package("good", "1.0", "MIT License", ("/x/LICENSE",))


def by_hand(name: str) -> dict[str, Any]:
    entry = {"package": name, "text": "LICENSE"}
    return RULES | {"byHand": {"python": [entry], "pythonBeside": []}}


def test_a_package_is_named_with_its_licence_and_its_text() -> None:
    assert "good 1.0: MIT\n  /x/LICENSE" in notices([GOOD], RULES, OURS)


@pytest.mark.parametrize(
    ("package", "said"),
    [
        (Package("strict", "1", "AGPL-3.0-only", ("/x/LICENSE",)), "'AGPL-3.0-only', which nobody"),
        (Package("silent", "1", "", ("/x/LICENSE",)), "'', which nobody accepted"),
        (Package("bare", "1", "MIT", ()), "bare: it has no licence text"),
    ],
)
def test_one_that_cannot_be_sent_on_stops_the_build(package: Package, said: str) -> None:
    with pytest.raises(ValueError, match=said):
        notices([GOOD, package], RULES, OURS)


def test_a_text_we_keep_stands_in_for_a_missing_one() -> None:
    bare = Package("bare", "1", "Apache-2.0", ())
    assert "Apache License" in notices([bare], by_hand("bare"), OURS)


@pytest.mark.parametrize(
    ("packages", "said"),
    [([GOOD], "it has a text of its own now"), ([], "names it, and it is not here")],
)
def test_an_entry_nothing_needs_stops_the_build(packages: list[Package], said: str) -> None:
    with pytest.raises(ValueError, match=said):
        notices(packages, by_hand("good"), OURS)


def test_an_empty_text_or_a_module_is_none(tmp_path: Path) -> None:
    from importlib.metadata import PathDistribution

    info = tmp_path / "odd-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Metadata-Version: 2.4\nName: odd\nVersion: 1.0\nLicense: MIT\n")
    (info / "RECORD").write_text("odd-1.0.dist-info/LICENSE,,\nodd_license.py,,\n")
    (tmp_path / "odd_license.py").write_text("def check(): ...")
    (info / "LICENSE").write_text("")
    assert read(PathDistribution(info)) == Package("odd", "1.0", "MIT", ())


def test_the_texts_we_keep_are_there() -> None:
    release = REPO / "ops" / "release"
    rules = json.loads((release / "licences.json").read_text(encoding="utf-8"))
    kept = [each["text"] for some in rules["byHand"].values() for each in some if "text" in each]
    for name in kept:
        path = OURS if name == "LICENSE" else release / name
        assert path.read_text(encoding="utf-8").strip(), name
