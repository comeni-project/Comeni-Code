"""What every kit shares (second audit, part 8, R4): a name, a line for the builder, a schema read
one way, an example, rules beyond the schema, and registration as it is defined. A family (problem
kits, question kits) is a subclass that declares its own `KITS`; a name is unique in its family."""

import json
from abc import ABC, abstractmethod
from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar

Params = Mapping[str, object]


def schema_of(name: str) -> Mapping[str, object]:
    """A kit's params schema, `schemas/<name>.json` beside this module."""
    path = Path(__file__).resolve().parent / "schemas" / f"{name}.json"
    read: Mapping[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return read


class Registered(ABC):
    """A kit: registered in its family's `KITS` as its class is defined."""

    KITS: ClassVar[dict[str, Any]]  # each family declares its own
    name: ClassVar[str]
    about: ClassVar[str]  # one line, for the builder
    schema: ClassVar[Mapping[str, object]]

    def __init_subclass__(cls, **rest: Any) -> None:
        super().__init_subclass__(**rest)
        if "KITS" in vars(cls):  # a family, not a kit
            return
        assert cls.name not in cls.KITS, f"two kits are named {cls.name}"
        cls.KITS[cls.name] = cls()

    @abstractmethod
    def rules(self, params: Params) -> list[tuple[str, str]]:
        """(path, message) for what the schema cannot say."""
