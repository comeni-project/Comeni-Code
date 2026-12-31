"""A site's settings: each declared once, by the app that uses it, and read when it is used
(settings 1, S1 to S3). The API, the worker and beat are separate programs, so a value is never
copied into Django's settings, and a change needs no restart.

An app names its options in its `AppConfig` (`options`). A variable in `.env` wins over the page."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

from django.apps import apps
from django.conf import settings
from django.utils.module_loading import import_string

from code_api.errors import DomainError
from code_api.installation.models import Kept

__all__ = ["Kept", "NoSuchOption", "NotThat", "Option", "SetInFiles", "get", "keep", "options"]


class NoSuchOption(DomainError):
    code, status = "CA0123", 404
    says = "No setting has that name."


class SetInFiles(DomainError):
    code = "CA0124"

    def __init__(self, option: Option) -> None:
        super().__init__(f"{option.label} is set by {option.variable} in .env, which wins.")


class NotThat(DomainError):
    """A value a setting cannot hold, in a sentence."""

    code, status = "CA0125", 422


def _any(value: str) -> str:
    return value


@dataclass(frozen=True)
class Option:
    key: str
    label: str
    help: str  # one line: what it is, and where it shows
    variable: str  # what sets it in `.env`; Django's settings hold it by the same name
    check: Callable[[str], str] = _any  # the value as it is kept, or `NotThat`

    @property
    def pinned(self) -> str | None:
        value: str | None = getattr(settings, self.variable)
        return value


@cache
def options() -> dict[str, Option]:
    declared: list[Option] = [
        option
        for config in apps.get_app_configs()
        for path in getattr(config, "options", ())
        for option in import_string(path)
    ]
    found = {option.key: option for option in declared}
    assert len(found) == len(declared), "two settings have one key"
    return found


def get(key: str) -> str | None:
    """What the setting is now: its variable, else what the page kept, else None."""
    option = options()[key]
    if option.pinned is not None:
        return option.pinned
    return Kept.objects.filter(key=key).values_list("value", flat=True).first()


def keep(key: str, value: str, *, by: int) -> None:
    """Keep a value; an empty one is no value. `by` is an account's key."""
    option = options().get(key)
    if option is None:
        raise NoSuchOption()
    if option.pinned is not None:
        raise SetInFiles(option)
    value = value.strip()
    if value == "":
        Kept.objects.filter(key=key).delete()
        return
    Kept.objects.update_or_create(
        key=key, defaults={"value": option.check(value), "changed_by_id": by}
    )
