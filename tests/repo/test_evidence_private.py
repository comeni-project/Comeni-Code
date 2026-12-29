"""Authors see aggregates, never an individual learner (invariant 9; M8.2 D4): nothing in Studio's
apps imports the learner's evidence."""

from pathlib import Path

from places import REPO
from repo.test_litellm_door import importers_of

CODE_API = REPO / "apps" / "api" / "src" / "code_api"
STUDIO = [CODE_API / app for app in ("drafts", "landing", "assist", "review", "requests", "tracks")]


def test_nothing_in_studio_imports_learning() -> None:
    assert all(app.is_dir() for app in STUDIO)  # a renamed app would make this pass with nothing
    found = importers_of("code_api.learning")
    assert [path for path in found if any(app in path.parents for app in STUDIO)] == []


def test_the_check_sees_studio_import_the_evidence(tmp_path: Path) -> None:
    """Planted (part 7, G1): a Studio app reaching the learner's evidence is found."""
    review = tmp_path / "review"
    review.mkdir()
    (review / "x.py").write_text("from code_api.learning import services\n")
    assert importers_of("code_api.learning", [tmp_path]) == [review / "x.py"]
