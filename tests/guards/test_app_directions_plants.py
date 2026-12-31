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


def test_a_state_handed_over_in_a_dict_is_seen(tmp_path: Path) -> None:
    # The shape _reviewed and _restored took before the moves tables (states and writers, S5).
    root = planted(
        tmp_path, {"review/_x.py": "def f(d, write):\n    write(d, {'state': 'open', 'n': 1})\n"}
    )
    assert scan(root, HELD).writes != []


def test_fields_spread_into_a_write_are_seen(tmp_path: Path) -> None:
    root = planted(
        tmp_path,
        {"review/_x.py": "def f(changes):\n    Draft.objects.filter(pk=1).update(**changes)\n"},
    )
    assert scan(root, HELD).writes != []


def test_a_field_named_by_a_variable_is_seen(tmp_path: Path) -> None:
    root = planted(
        tmp_path,
        {
            "review/_x.py": (
                "def f(d, fields):\n    for k, v in fields.items():\n        setattr(d, k, v)\n"
            )
        },
    )
    assert scan(root, HELD).writes != []


def test_a_state_built_by_dict_or_a_model_is_seen(tmp_path: Path) -> None:
    root = planted(
        tmp_path,
        {
            "review/_x.py": (
                "def f(d, write):\n    write(d, dict(state='open'))\n"
                "def g():\n    Draft(state='open').save()\n"
            )
        },
    )
    assert len(scan(root, HELD).writes) == 2


def test_a_write_in_an_outward_module_is_still_seen(tmp_path: Path) -> None:
    root = planted(
        tmp_path,
        {
            "review/api.py": (
                "def f():\n    Draft.objects.create(state='open')\n    return {'state': 'open'}\n"
            )
        },
    )
    assert [found.split(": ", 1)[1] for found in scan(root, HELD).writes] == ["state in f"]


def test_another_apps_module_imported_whole_is_seen(tmp_path: Path) -> None:
    root = planted(tmp_path, {"review/_x.py": "import code_api.drafts._look\n"})
    found = scan(root, HELD)
    assert any("code_api.drafts._look" in each for each in found.private)


def test_an_app_imported_from_the_package_is_seen(tmp_path: Path) -> None:
    """`from code_api import drafts` names the app's package, not its services (part 7's review)."""
    root = planted(tmp_path, {"review/_x.py": "from code_api import drafts\n"})
    assert any("code_api.drafts" in each for each in scan(root, HELD).private)


def test_a_top_file_may_import_its_top_only_module_whole(tmp_path: Path) -> None:
    """TOP_ONLY holds for `import code_api.x.y` as for `from code_api.x.y import …`."""
    apps = HELD | {"accounts"}
    root = planted(tmp_path, {"review/api.py": "import code_api.accounts.access\n"})
    (root / "accounts").mkdir()
    (root / "accounts" / "access.py").write_text("")
    assert scan(root, apps).private == []
    (root / "review" / "_y.py").write_text("import code_api.accounts.access\n")
    assert [each.split(": ")[1] for each in scan(root, apps).private] == [
        "code_api.accounts.access"
    ]


def test_a_role_is_held_in_accounts_and_is_another_word_elsewhere(tmp_path: Path) -> None:
    """Self-hosting part 5, A9: a model prompt has a `role` too."""
    apps = HELD | {"accounts"}
    (tmp_path / "code_api" / "accounts").mkdir(parents=True)
    root = planted(tmp_path, {"review/_x.py": "def f():\n    return [{'role': 'system'}]\n"})
    assert scan(root, apps).writes == []
    (root / "accounts" / "_x.py").write_text(
        "def f(u):\n    u.role = 'operator'\n    u.is_active = True\n"
        "    AccessEvent.objects.create(account=u, kind='role')\n"
    )
    assert len(scan(root, apps).writes) == 3
