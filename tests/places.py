"""Where things are, for every test tree: `from places import SALMON`."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures"
SALMON = FIXTURES / "salmon"  # 26 real nodes and their registries
