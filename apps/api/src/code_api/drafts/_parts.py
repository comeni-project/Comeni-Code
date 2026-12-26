"""What other apps add to a draft's page (part 10 spec, A3.6): `drafts` declares the part, the app
that knows it implements it and names the class in its `AppConfig` (`draft_parts`), so `drafts`
names no app above it. A part answers for many drafts at once."""

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from functools import cache
from typing import ClassVar

from django.apps import apps
from django.utils.module_loading import import_string

from code_api.drafts.models import Draft


class DraftPart(ABC):
    field: ClassVar[str]  # the page's field it fills

    @abstractmethod
    def fill(self, drafts: Sequence[Draft]) -> Mapping[int, object]:
        """What it says of each draft, by the draft's key; one it has nothing for is left out."""


@cache
def parts() -> tuple[DraftPart, ...]:
    """Every installed app's parts, in the order the apps are installed."""
    return tuple(
        import_string(path)()
        for config in apps.get_app_configs()
        for path in getattr(config, "draft_parts", ())
    )
