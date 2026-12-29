"""Authors see aggregates, never an individual learner (invariant 9; M8.2 D4): nothing in Studio's
apps imports the learner's evidence."""

from pathlib import Path

from places import REPO
from repo.test_litellm_door import importers_of

CODE_API = REPO / "apps" / "api" / "src" / "code_api"
STUDIO = [CODE_API / app for app in ("drafts", "landing", "assist", "review", "requests", "tracks")]


def in_studio(sources: list[Path], studio: list[Path]) -> list[Path]:
    """The files in Studio's apps that import the learner's evidence."""
    found = importers_of("code_api.learning", sources)
    return [path for path in found if any(app in path.parents for app in studio)]


def test_nothing_in_studio_imports_learning() -> None:
    assert all(app.is_dir() for app in STUDIO)  # a renamed app would make this pass with nothing
    assert in_studio([CODE_API], STUDIO) == []


def test_the_check_sees_studio_import_the_evidence(tmp_path: Path) -> None:
    """Planted (part 7, G1): a Studio app reaching the evidence, however written, is found; the
    learning app reading itself is not."""
    code_api = tmp_path / "code_api"
    review, learning = code_api / "review", code_api / "learning"
    review.mkdir(parents=True)
    learning.mkdir()
    (review / "a.py").write_text("from code_api.learning import services\n")
    (review / "b.py").write_text("from code_api import learning\n")
    (review / "c.py").write_text("from ..learning import services\n")
    (review / "d.py").write_text("import code_api.learning.services\n")
    (review / "e.py").write_text("from code_api import drafts\n")
    (learning / "f.py").write_text("from code_api.learning import evidence\n")
    assert in_studio([tmp_path], [review]) == [
        review / name for name in ("a.py", "b.py", "c.py", "d.py")
    ]
