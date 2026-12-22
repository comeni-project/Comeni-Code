"""tests/fixtures/figures/served.json is what code-figures serves today (part 8 spec, K6).

Regenerate it from tests/: `uv run python -m figures.served`."""

from figures.served import SERVED, served


def test_the_web_tests_read_what_the_server_serves() -> None:
    assert SERVED.read_text(encoding="utf-8") == served(), (
        "served.json is stale: cd tests && uv run python -m figures.served"
    )
