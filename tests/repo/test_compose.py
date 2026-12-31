"""What the containers promise wherever they run (self-hosting part 1: H1, H6, H9 to H11)."""

import re
from typing import Any

import yaml
from places import REPO

STACK: dict[str, Any] = yaml.safe_load((REPO / "compose.yaml").read_text(encoding="utf-8"))
SERVICES: dict[str, Any] = STACK["services"]
OLD = r"CODE_ALLOWED_HOSTS|CODE_SECURE_COOKIES|X-Forwarded-Proto"
EXAMPLE = (REPO / ".env.example").read_text(encoding="utf-8")


def test_every_log_has_a_limit() -> None:
    for name, service in SERVICES.items():
        assert service.get("logging") == {
            "driver": "json-file",
            "options": {"max-size": "10m", "max-file": "5"},
        }, name


def test_redis_asks_for_a_password() -> None:
    command = SERVICES["redis"]["command"]
    password = command[command.index("--requirepass") + 1]
    assert SERVICES["redis"]["environment"]["REDISCLI_AUTH"] == password  # its own check
    assert SERVICES["api"]["environment"]["CODE_REDIS_URL"] == f"redis://:{password}@redis:6379/0"
    assert f"CODE_REDIS_URL=redis://:{password}@localhost:6380/0" in EXAMPLE


def test_the_worker_runs_two_processes() -> None:
    command = SERVICES["worker"]["command"]
    assert command[command.index("--concurrency") + 1] == "2"


def test_the_webs_check_leaves_no_container() -> None:
    # Neither a redirect to HTTPS nor an outbound proxy can fail it.
    assert SERVICES["web"]["healthcheck"]["test"] == [
        "CMD",
        "bash",
        "-c",
        "exec 3<>/dev/tcp/127.0.0.1/80",
    ]


def test_the_address_is_said_once() -> None:
    files = ["compose.yaml", ".env.example", ".github/workflows/ci.yml", "CLAUDE.md"]
    ops = [path for path in (REPO / "ops").rglob("*") if "__pycache__" not in path.parts]
    files += [str(path.relative_to(REPO)) for path in ops if path.is_file()]
    for name in files:
        text = (REPO / name).read_text(encoding="utf-8")
        assert not re.search(OLD, text), name


# ── The stack an institution runs (self-hosting part 7) ──────────────────────────────────────────

SITE: dict[str, Any] = yaml.safe_load((REPO / "ops/site/compose.yaml").read_text(encoding="utf-8"))
STAYS = ("postgres", "redis", "api", "worker", "beat", "web")
ONCE = ("prepare", "migrate", "content")


def test_a_site_runs_as_this_stack_does() -> None:
    """Two files, since nearly every line of theirs differs; what must be equal is held here."""
    assert set(SITE["services"]) == {*STAYS, *ONCE, "restore"} and set(SERVICES) == {
        *STAYS,
        "migrate",
    }
    for name, ours in SERVICES.items():
        theirs = SITE["services"][name]
        for key in ("logging", "healthcheck", "command", "image"):
            if (name, key) != ("redis", "command"):  # its password is in a file there
                assert theirs.get(key) == ours.get(key), (name, key)
    assert SITE["name"] != STACK["name"]  # else they would share a database


def test_a_site_comes_back_after_a_reboot() -> None:
    for name in STAYS:
        assert SITE["services"][name]["restart"] == "unless-stopped", name
    for name in ONCE:
        assert "restart" not in SITE["services"][name], name


def test_nothing_serves_before_there_are_lessons() -> None:
    services = SITE["services"]
    for name in ("api", "worker", "beat"):
        needs = services[name]["depends_on"]["content"]
        assert needs == {"condition": "service_completed_successfully"}, name
    assert services["web"]["depends_on"] == {"api": {"condition": "service_healthy"}}
    assert "postgres-data:/var/lib/code/database:ro" in services["prepare"]["volumes"]


def test_a_restore_needs_nothing_that_may_be_broken() -> None:
    restore = SITE["services"]["restore"]
    assert restore["profiles"] == ["restore"]  # never started with the site
    assert restore["depends_on"] == {"postgres": {"condition": "service_healthy"}}


def test_the_tools_that_copy_a_database_are_of_its_version() -> None:
    dockerfile = (REPO / "apps/api/Dockerfile").read_text(encoding="utf-8")
    assert f"FROM {SERVICES['postgres']['image']} AS postgres\n" in dockerfile


def test_only_prepare_and_a_restore_write_a_sites_secrets() -> None:
    for name, service in SITE["services"].items():
        mounted = [each for each in service.get("volumes", []) if str(each).startswith("secrets:")]
        assert len(mounted) == (0 if name == "web" else 1), name
        assert all(each.endswith(":ro") for each in mounted) or name in ("prepare", "restore"), name


def test_the_site_gives_each_required_setting_a_line_to_fill() -> None:
    text = (REPO / "ops/site/compose.yaml").read_text(encoding="utf-8")
    example = (REPO / "ops/site/env.example").read_text(encoding="utf-8")
    required = re.findall(r"\$\{(CODE_\w+):\?", text)
    assert sorted(required) == ["CODE_RUN_BY", "CODE_WEB_ORIGIN"]
    for name in required:
        assert f"\n{name}=\n" in example, name
