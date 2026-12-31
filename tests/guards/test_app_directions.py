"""Apps use one another only through their public modules, along a graph with no cycle, and each
state has one writer (part 10 spec, A6). The scan holds the apps in `MOVED`; part 10 adds each as it
is built, and the last task makes it every app."""

import ast

import pytest

from code_graph import rings
from guards.apps import NEEDS, ROOT, SHELL_HELD, scan

FOUND = scan()


def test_needs_has_no_cycle() -> None:
    graph = {app: sorted(needs) for app, needs in NEEDS.items()}
    assert rings(graph) == []
    assert all(needed in NEEDS for needs in NEEDS.values() for needed in needs)


def test_every_import_between_apps_is_an_edge() -> None:
    assert FOUND.edges == []


def test_only_public_names_are_imported() -> None:
    assert FOUND.private == []


def test_no_code_api_import_inside_a_function() -> None:
    assert FOUND.inside == []


def test_no_query_on_another_apps_table() -> None:
    assert FOUND.tables == []


def test_a_state_is_written_only_by_its_writer() -> None:
    assert FOUND.writes == []


def named_apps(source: str) -> list[str]:
    """The apps a module names, as `from code_api.x …` or `import code_api.x`."""
    found = []
    for node in ast.walk(ast.parse(source)):
        modules = (
            [f"code_api.{alias.name}" for alias in node.names]
            if isinstance(node, ast.ImportFrom) and node.module == "code_api"
            else [node.module or ""]
            if isinstance(node, ast.ImportFrom)
            else [alias.name for alias in node.names]
            if isinstance(node, ast.Import)
            else []
        )
        for module in modules:
            parts = module.split(".")
            if parts[0] == "code_api" and len(parts) > 1 and parts[1] in NEEDS:
                found.append(module)
    return found


# The root modules (code_api/*.py) name no app; vocabulary.py, the web's door to the lists,
# reads each app only through its services (part 7, G1: every root module, not two).
DOOR = "vocabulary.py"
# `site.py` says what kind of site this is, which an operator sets (settings 2): it may read the one
# app that uses no other.
GROUND = {"site.py": "code_api.installation"}


def test_the_root_modules_name_no_app() -> None:
    if not SHELL_HELD:
        pytest.skip("until each app registers what it adds (part 10, the last task)")
    for root in sorted(ROOT.glob("*.py")):
        named = named_apps(root.read_text(encoding="utf-8"))
        if root.name == DOOR:
            named = [module for module in named if not module.endswith(".services")]
        assert [module for module in named if module != GROUND.get(root.name)] == [], root.name


def test_the_root_check_sees_an_app_however_named() -> None:
    planted = "import code_api.drafts._look\nfrom code_api.review import services\n"
    assert named_apps(planted) == ["code_api.drafts._look", "code_api.review"]


def test_the_root_check_sees_an_app_imported_from_the_package() -> None:
    assert named_apps("from code_api import drafts, errors\n") == ["code_api.drafts"]
