"""Authors see aggregates, never an individual learner (invariant 9; M8.2 D4): nothing in Studio
imports the learner's evidence."""

from places import REPO
from repo.test_litellm_door import importers_of

STUDIO = REPO / "apps" / "api" / "src" / "code_api" / "studio"


def test_nothing_in_studio_imports_learning() -> None:
    assert [path for path in importers_of("code_api.learning") if STUDIO in path.parents] == []
