"""How often something may be asked, counted in the shared cache (Redis)."""

import time

from allauth.account.adapter import get_adapter
from django.core.cache import cache
from django.http import HttpRequest
from django.utils.crypto import salted_hmac

from code_api.errors import DomainError

# Hourly bounds per scope: (per person, site-wide). Each scope counts only its own calls (#501).
# Goal suggestion's model, asked for anyone (#595: past it, plain search); the problem routes,
# which make and check datasets, counted together and generous, since no model is asked.
BOUNDS = {
    "requests": (20, 500),
    "route-text": (240, 5000),
    "goal-suggestions": (20, 500),
    "problems": (120, 5000),
}


class TooMany(DomainError):
    """More requests than an hour allows."""

    code, status = "CA0601", 429
    says = "Too many requests; try again later."


def over(key: str, limit: int, seconds: int) -> bool:
    """Count one more under `key` in the current window of `seconds`: whether it passes `limit`."""
    windowed = f"{key}:{int(time.time()) // seconds}"
    cache.add(windowed, 0, timeout=seconds + 100)
    return cache.incr(windowed) > limit


def client_address(request: HttpRequest) -> str:
    """The caller's address, as allauth's own limits find it (#611): `CODE_TRUSTED_PROXY_COUNT`
    says how many proxies added theirs to X-Forwarded-For. Without the header (runserver), the
    socket's address."""
    return str(get_adapter().get_client_ip(request))


def allowed(request: HttpRequest, scope: str) -> bool:
    """Count one more call under `scope`: whether it is within its bounds. Someone signed in is
    counted as themselves, so a lab behind one address does not share one limit (self-hosting
    part 1, H5); anyone else by address. Either is kept only as a salted hash."""
    person, site = BOUNDS[scope]
    user = request.user
    who = f"user:{user.pk}" if user.is_authenticated else client_address(request)
    caller = salted_hmac(scope, who, algorithm="sha256").hexdigest()
    return not (over(f"{scope}:{caller}", person, 3600) or over(f"{scope}:all", site, 3600))


def limit(request: HttpRequest, scope: str) -> None:
    """One more call under `scope`, refused past its bounds."""
    if not allowed(request, scope):
        raise TooMany()
