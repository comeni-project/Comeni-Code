"""A kit with some members changed, for a test: `altered(kit, solve=broken)`. A kit is a class
(part 8 spec, K4), so the copy holds the change as its own attribute and the registry is untouched
unless the test patches it in."""

import copy
from typing import Any


def altered[T](kit: T, **members: Any) -> T:
    made = copy.copy(kit)
    for name, value in members.items():
        object.__setattr__(made, name, value)
    return made
