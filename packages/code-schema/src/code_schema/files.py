"""A node's folder as its files: what is read from disk, kept by a draft and landed in git.

One value for all three, texts by their path in the folder, so a new file in a node's folder is
read in `node.py`, written in `writer.py`, and needs nothing where files are only carried.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from code_schema.problems import Problem

NODE_FILE = "node.yaml"
BODY_FILE = "body.md"
EXAM_FILE = "exam.yaml"
PROBLEM_FILE = "problem.yaml"
PROVENANCE_FILE = "provenance.json"
FIGURE_FOLDER = "figures"
IMAGE_FOLDER = "images"

NEEDED = (NODE_FILE, BODY_FILE)
# The texts at the folder's top, in the order a person reads them.
TEXTS = (*NEEDED, EXAM_FILE, PROBLEM_FILE, PROVENANCE_FILE)


@dataclass(frozen=True)
class NodeFiles:
    texts: Mapping[str, str]
    images: Mapping[str, bytes] | None = None  # by name; None when only the texts are at hand

    @property
    def figures(self) -> dict[str, str]:
        """The files in figures/, by name."""
        inside = f"{FIGURE_FOLDER}/"
        return {
            path.removeprefix(inside): text
            for path, text in self.texts.items()
            if path.startswith(inside)
        }

    @classmethod
    def read(cls, folder: Path, *, where: str) -> tuple[NodeFiles, list[Problem]]:
        """The folder's files, and a problem for each text that is not UTF-8, which is left out."""
        texts: dict[str, str] = {}
        problems: list[Problem] = []
        for path in _texts_in(folder):
            name = path.relative_to(folder).as_posix()
            try:
                # Line endings untranslated: a body goes back byte for byte.
                texts[name] = path.read_text(encoding="utf-8", newline="")
            except UnicodeDecodeError:
                said = "the file is not UTF-8"
                problems.append(Problem(file=f"{where}{name}", code="CS0022", message=said))
        images = {path.name: path.read_bytes() for path in _inside(folder / IMAGE_FOLDER)}
        return cls(texts, images), problems

    def write(self, folder: Path) -> None:
        """The texts as they are, and none left of those the node no longer has."""
        folder.mkdir(parents=True, exist_ok=True)
        for stale in list(_texts_in(folder)):
            if stale.relative_to(folder).as_posix() not in self.texts:
                stale.unlink()
        for name, text in self.texts.items():
            path = folder / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="")


def _texts_in(folder: Path) -> Iterator[Path]:
    yield from (path for name in TEXTS if (path := folder / name).is_file())
    yield from _inside(folder / FIGURE_FOLDER)


def _inside(folder: Path) -> Iterator[Path]:
    if folder.is_dir():
        yield from (path for path in sorted(folder.iterdir()) if path.is_file())
