"""The static guard sees each kind of break it claims to (part 10's final review): watched failing
against planted code in a scratch tree, since the real tree has none."""

from pathlib import Path

from guards.apps import scan

HELD = frozenset({"drafts", "landing", "review"})


def planted(tmp_path: Path, files: dict[str, str]) -> Path:
    root = tmp_path / "code_api"
    for app in HELD:
        (root / app).mkdir(parents=True, exist_ok=True)
        (root / app / "__init__.py").write_text("")
    (root / "drafts" / "models.py").write_text("class Draft:\n    state = 1\n")
    for name, text in files.items():
        (root / name).write_text(text)
    return root


def test_a_table_read_through_a_module_alias_is_seen(tmp_path: Path) -> None:
    root = planted(
        tmp_path,
        {
            "review/_steps.py": (
                "from code_api.drafts import services as drafts\n\n"
                "def f():\n    return drafts.Draft.objects.all()\n"
            )
        },
    )
    assert any("drafts.Draft.objects" in found for found in scan(root, HELD).tables)


def test_a_state_written_outside_its_apps_writer_is_seen(tmp_path: Path) -> None:
    root = planted(tmp_path, {"landing/_other.py": "def f(made):\n    made.state = 'open'\n"})
    assert scan(root, HELD).writes != []


def test_a_state_set_by_setattr_is_seen(tmp_path: Path) -> None:
    root = planted(tmp_path, {"review/_x.py": "def f(d):\n    setattr(d, 'state', 'open')\n"})
    assert scan(root, HELD).writes != []


def test_an_apps_writer_may_write_its_state(tmp_path: Path) -> None:
    root = planted(
        tmp_path, {"landing/_batch.py": "def _set(made, state):\n    made.state = state\n"}
    )
    assert scan(root, HELD).writes == []


def test_a_log_made_outside_its_writer_is_seen(tmp_path: Path) -> None:
    root = planted(
        tmp_path,
        {"drafts/_saving.py": "def f(d):\n    DraftEvent.objects.create(draft=d, kind='opened')\n"},
    )
    assert scan(root, HELD).writes != []
