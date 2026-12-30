"""A content package: the published content as one file (self-hosting part 4, P1, P7)."""

import gzip
import io
import tarfile
from collections.abc import Callable
from pathlib import Path

import pytest
from places import SALMON

from code_schema import read_content
from code_schema.cli import main
from code_schema.packages import Package, read_package, write_package

COMMIT = "b6956619aab578817ef68335830af9f117f8ae84"
THIS = Package(version=13, commit=COMMIT)


def held(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def archive(files: dict[str, bytes], **member: object) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            for key, value in member.items():
                setattr(info, key, value)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


MANIFEST = f'version: 13\ncommit: "{COMMIT}"\n'.encode()


def test_a_package_read_back_is_the_content(tmp_path: Path) -> None:
    package, problems = read_package(write_package(SALMON, THIS), tmp_path)
    assert (package, problems) == (THIS, [])
    files = held(tmp_path)
    assert files.pop("package.yaml") == MANIFEST
    assert files == held(SALMON)
    assert read_content(tmp_path).digests == read_content(SALMON).digests


def test_it_holds_the_content_and_its_licence_only(tmp_path: Path) -> None:
    root = tmp_path / "content"
    root.mkdir()
    for path, data in held(SALMON).items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(data)
    (root / ".github").mkdir()
    for name in ("README.md", "MAINTAINERS", "LICENSE", ".github/x.yml"):
        (root / name).write_text("x", encoding="utf-8")
    (root / "names.yaml").write_text("removed: [old]\n", encoding="utf-8")
    into = tmp_path / "into"
    into.mkdir()
    read_package(write_package(root, THIS), into)
    assert set(held(into)) - set(held(SALMON)) == {"package.yaml", "LICENSE", "names.yaml"}


def test_the_same_content_gives_the_same_bytes(tmp_path: Path) -> None:
    into = tmp_path / "copy"
    into.mkdir()
    first = write_package(SALMON, THIS)
    read_package(first, into)  # files with other times and another order on disk
    assert write_package(into, THIS) == first


def test_a_commit_of_digits_alone_reads_back(tmp_path: Path) -> None:
    digits = Package(version=1, commit="0" * 38 + "16")
    assert read_package(write_package(SALMON, digits), tmp_path) == (digits, [])


BAD: dict[str, Callable[[], bytes]] = {
    "not an archive": lambda: b"<html>Not found</html>",
    "empty": lambda: b"",
    "cut short": lambda: write_package(SALMON, THIS)[:-2000],
    "a byte changed": lambda: write_package(SALMON, THIS)[:-9] + b"\0" * 9,
    "no manifest": lambda: archive({"regions.yaml": b""}),
    "no version": lambda: archive({"package.yaml": f"commit: {COMMIT}\n".encode()}),
    "version zero": lambda: archive({"package.yaml": MANIFEST.replace(b"13", b"0")}),
    "version true": lambda: archive({"package.yaml": MANIFEST.replace(b"13", b"true")}),
    "a short commit": lambda: archive({"package.yaml": b"version: 13\ncommit: b695661\n"}),
    "a path outside": lambda: archive({"package.yaml": MANIFEST, "../x": b"x"}),
    "a path from the root": lambda: archive({"package.yaml": MANIFEST, "/tmp/x": b"x"}),
    "a device": lambda: archive({"package.yaml": MANIFEST}, type=tarfile.CHRTYPE),
}


@pytest.mark.parametrize("name", BAD)
def test_what_is_not_a_package_is_refused_in_words(tmp_path: Path, name: str) -> None:
    into = tmp_path / "into"
    into.mkdir()
    package, problems = read_package(BAD[name](), into)
    assert package is None
    assert [p.code for p in problems] == ["CS0711"]
    assert problems[0].message
    assert not (tmp_path / "x").exists()


def test_one_that_unpacks_to_too_much_is_refused_before_it_is_written(tmp_path: Path) -> None:
    data = archive({"package.yaml": MANIFEST, "big": b"\0" * 5_000_000})
    package, problems = read_package(data, tmp_path, limit=1_000_000)
    assert package is None and "1 MB" in problems[0].message
    assert not (tmp_path / "big").exists()


def test_the_command_writes_a_package(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "content.tar.gz"
    asked = ["package", str(SALMON), "--version", "13", "--commit", COMMIT, "--output", str(out)]
    assert main(asked) == 0
    assert out.read_bytes() == write_package(SALMON, THIS)
    assert "content 13: 26 nodes" in capsys.readouterr().out
    assert gzip.decompress(out.read_bytes())


def test_the_command_refuses_content_with_a_problem_or_no_nodes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "content.tar.gz"
    root = tmp_path / "content"
    root.mkdir()
    (root / "regions.yaml").write_bytes((SALMON / "regions.yaml").read_bytes())
    asked = ["package", str(root), "--version", "1", "--commit", COMMIT, "--output", str(out)]
    assert main(asked) == 1
    assert "no nodes" in capsys.readouterr().err
    (root / "regions.yaml").unlink()
    assert main(asked) == 1
    assert "CS0601" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main([*asked[:3], "0", *asked[4:]])
    assert not out.exists()


def test_the_command_writes_nothing_it_cannot_read_back(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "content.tar.gz"
    asked = ["package", str(SALMON), "--version", "1", "--commit", "b695661", "--output", str(out)]
    assert main(asked) == 1
    assert "40 hexadecimal" in capsys.readouterr().out
    assert not out.exists()
