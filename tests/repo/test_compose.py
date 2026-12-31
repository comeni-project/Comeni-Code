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
