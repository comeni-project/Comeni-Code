"""What sets a site up, said in one place (settings 3, L5): an app names a function in its
`AppConfig` (`steps`) that returns its own. Nothing is stored or ticked: a step is done when it is
so. Like `notices.py`, it names no app."""

from collections.abc import Iterator
from functools import cache
from typing import Protocol

from django.apps import apps
from django.utils.module_loading import import_string
from pydantic import BaseModel


class Step(BaseModel):
    says: str
    done: bool
    needed: bool = True  # false: the site is whole without it
    link: str | None = None  # a page of this site; None: on the server, as it says


class Steps(Protocol):
    def __call__(self) -> Iterator[Step]: ...


@cache
def _named() -> tuple[Steps, ...]:
    return tuple(
        import_string(path)
        for config in apps.get_app_configs()
        for path in getattr(config, "steps", ())
    )


def now() -> list[Step]:
    """The needed ones first."""
    return sorted((step for each in _named() for step in each()), key=lambda step: not step.needed)


def left() -> int:
    """How many needed ones are not done."""
    return sum(step.needed and not step.done for step in now())
