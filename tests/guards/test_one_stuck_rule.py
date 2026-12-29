"""One rule for stuck, in one place (part 9 spec, J4, J6).

Before part 9, four modules each decided when a model run had died (a deadline, five minutes
queued, two, six), and wrote or read their own `started_at`, `deadline_at` and `queued_at`. Now a
run is a `Job`, and only `code_api/jobs/` compares a run's time with a bound. This finds one of the
old rules coming back. Landing is not a model run and keeps its own (`STUCK_AFTER`).
"""

import re
from pathlib import Path

from places import REPO

FOUND = [
    re.compile(r"\bSTUCK\b"),  # a module's own bound for a dead run
    re.compile(r"\b(deadline_at|queued_at|grouping_started_at)\b"),  # a run's times, by hand
    re.compile(r"\bdef expire\b"),  # a sweep of its own
    re.compile(r"""state\s*=\s*["']stuck["']"""),  # writing stuck by hand
]
HOME = "apps/api/src/code_api/jobs/"


def found(root: Path) -> list[str]:
    src = root / "apps/api/src/code_api"
    return [
        f"{path.relative_to(root)}:{number}: {line.strip()}"
        for path in sorted(src.rglob("*.py"))
        if "migrations" not in path.parts and not str(path.relative_to(root)).startswith(HOME)
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if any(pattern.search(line) for pattern in FOUND)
    ]


def test_only_jobs_decides_when_a_model_run_is_stuck() -> None:
    assert found(REPO) == []


def test_the_guard_sees_a_stuck_rule_of_its_own(tmp_path: Path) -> None:
    """Planted (part 7, G1): a bound and a run's time kept outside jobs/."""
    app = tmp_path / "apps/api/src/code_api/drafting"
    app.mkdir(parents=True)
    (app / "x.py").write_text("STUCK = 300\nrow.deadline_at = now\n")
    (tmp_path / "apps/api/src/code_api/jobs").mkdir()
    (tmp_path / "apps/api/src/code_api/jobs/lifecycle.py").write_text("STUCK = 300\n")
    assert [line.split(": ", 1)[0] for line in found(tmp_path)] == [
        "apps/api/src/code_api/drafting/x.py:1",
        "apps/api/src/code_api/drafting/x.py:2",
    ]
