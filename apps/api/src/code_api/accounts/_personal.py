"""What apps above hold of a person (part 10 spec, A3.6): declared here, implemented by them."""

from abc import ABC, abstractmethod
from functools import cache
from typing import ClassVar

from django.apps import apps
from django.utils.module_loading import import_string

from code_api.accounts.models import User


class Personal(ABC):
    """What an app above holds of a person (part 10 spec, A3.6): what their export holds, and what
    forgetting them deletes. An app implements it and names the class in its `AppConfig`
    (`personal`), so `accounts` names no app."""

    key: ClassVar[str]  # its entry in the export

    @abstractmethod
    def export(self, user: User) -> list[dict[str, object]]: ...

    @abstractmethod
    def forget(self, user: User) -> None: ...


@cache
def personal() -> tuple[Personal, ...]:
    """Every installed app's `Personal`, in the order the apps are installed."""
    return tuple(
        import_string(path)()
        for config in apps.get_app_configs()
        for path in getattr(config, "personal", ())
    )
