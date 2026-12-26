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


def test_the_shell_names_no_app() -> None:
    if not SHELL_HELD:
        pytest.skip("until each app registers what it adds (part 10, the last task)")
    for shell in ("api.py", "celery.py"):
        tree = ast.parse((ROOT / shell).read_text(encoding="utf-8"))
        named = [
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.split(".")[1:2] in ([app] for app in NEEDS)
        ]
        assert named == [], shell
