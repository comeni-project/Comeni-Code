"""Whether lessons are written on this site (self-hosting part 4, P9): the one place that decides,
and the one refusal. A site that follows published packages has no writing, and says so before it
asks who is calling."""

from collections.abc import Callable
from functools import wraps
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponseBase
from ninja import NinjaAPI

from code_api.errors import DomainError


class WrittenElsewhere(DomainError):
    code, status = "CA0118", 404
    says = "Lessons are written on another site."


def authoring() -> bool:
    return settings.CODE_CONTENT_PACKAGES is None


def only_where_written(api: NinjaAPI) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """A Ninja `view` decorator, which runs before sign-in is checked. It answers rather than
    raises: Ninja's handlers are inside what it wraps."""

    def decorate(run: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(run)
        def asked(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
            if not authoring():
                return api.on_exception(request, WrittenElsewhere())
            answer: HttpResponseBase = run(request, *args, **kwargs)
            return answer

        return asked

    return decorate
