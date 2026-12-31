"""What kind of site this is: the one place that says whether lessons are written here
(self-hosting part 4, P9), who may sign up and whether mail is sent (part 5, A3 and A4), and
which release it runs (part 6, L2).

Writing has one refusal here: a site that follows published packages has no writing, and says so
before it asks who is calling."""

from collections.abc import Callable
from functools import wraps
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponseBase, JsonResponse
from django.utils.deprecation import MiddlewareMixin
from ninja import NinjaAPI

from code_api.errors import DomainError
from code_api.installation import services as installation


class WrittenElsewhere(DomainError):
    code, status = "CA0118", 404
    says = "Lessons are written on another site."


class Closed(DomainError):
    code, status = "CA0122", 503
    says = "This site is being restored or upgraded. Come back soon."


def closed() -> bool:
    """Restored and not yet opened (part 8, B8), or upgraded and not yet confirmed (part 9, U2)."""
    return bool(settings.CODE_CLOSED)


def authoring() -> bool:
    """Whether lessons are written here; if not, it shows published ones (settings 3, L1)."""
    return installation.get("lessons", "lessons.from") == "here"


def sign_up_open() -> bool:
    """Whether anyone may make an account; closed, an operator adds people. Without mail nobody
    could finish, so it is closed then too (settings 2, P4)."""
    return installation.get("people", "people.sign_up") == "open" and sends_mail()


def sends_mail() -> bool:
    return installation.mail_reaches_people()


class ReleaseHeader(MiddlewareMixin):
    """Every answer says which release gave it, so an open page learns of a new one (self-hosting
    part 6, L7). Development says nothing. A hook on the way out only: around the whole request, it
    would be what `tests/writes.py` finds behind every library's write."""

    def process_response(
        self, request: HttpRequest, response: HttpResponseBase
    ) -> HttpResponseBase:
        if settings.CODE_RELEASE:
            response["Comeni-Code-Release"] = str(settings.CODE_RELEASE)
        return response


class ClosedGate(MiddlewareMixin):
    """The one way in to a closed site is its health."""

    def process_request(self, request: HttpRequest) -> HttpResponseBase | None:
        if not closed() or request.path == "/api/health":
            return None
        said = Closed()
        return JsonResponse(said.body().model_dump(), status=said.status)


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
