"""What needs an operator, said in one place (self-hosting part 7, I8): an app names a function in
its `AppConfig` (`notices`) that returns what it has to say now. Nothing is stored or dismissed: a
notice goes when its reason goes."""

from collections.abc import Iterator
from functools import cache
from typing import Protocol

from django.apps import apps
from django.utils.module_loading import import_string
from pydantic import BaseModel


class Notice(BaseModel):
    says: str  # what is so, and what to do about it
    link: str | None = None  # where to read more


class Notices(Protocol):
    def __call__(self) -> Iterator[Notice]: ...


@cache
def _named() -> tuple[Notices, ...]:
    return tuple(
        import_string(path)
        for config in apps.get_app_configs()
        for path in getattr(config, "notices", ())
    )


def now() -> list[Notice]:
    return [notice for each in _named() for notice in each()]
