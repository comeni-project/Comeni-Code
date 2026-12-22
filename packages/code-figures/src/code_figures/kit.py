"""What a figure kit is (part 8 spec, K3): one class per component, registered as it is defined.

A kit holds its data's schema (`schemas/<name>.json`, read once), a starter a new figure begins
from, the checks its schema cannot say, what it computes from the data for the page to draw, and
the tasks a learner may do with it (M6FA.2). Adding a component is engineering work under code
review (W5.3): a subclass beside these, and its schema; a schema only widens once content uses it.
"""

from __future__ import annotations

import json
from abc import ABC
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path
from typing import Any, ClassVar

from code_figures.findings import Finding
from code_figures.schema import Schema
from code_figures.tasks import Task

_SCHEMAS = Path(__file__).resolve().parent / "schemas"

Data = Mapping[str, object]


class FigureKit(ABC):
    KITS: ClassVar[dict[str, FigureKit]] = {}  # every kit, by the component name a figure gives

    name: ClassVar[str]
    codes: ClassVar[frozenset[str]] = frozenset()  # the codes its own checks give
    starter: ClassVar[Data]
    tasks: ClassVar[Mapping[str, Task]] = {}  # what a learner may do with it; most have none

    def __init_subclass__(cls, **rest: Any) -> None:
        super().__init_subclass__(**rest)
        assert cls.name not in FigureKit.KITS, f"two figure kits are named {cls.name}"
        FigureKit.KITS[cls.name] = cls()

    @cached_property
    def schema(self) -> Schema:
        found: Schema = json.loads((_SCHEMAS / f"{self.name}.json").read_text(encoding="utf-8"))
        return found

    def check(self, data: Data) -> list[Finding]:
        """What the schema cannot say; asked only of data the schema takes."""
        return []

    def derive(self, data: Data) -> dict[str, object]:
        """What the page draws and nobody writes; only for data with no findings."""
        return {}
