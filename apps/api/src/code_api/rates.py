"""How often something may be asked, counted in the shared cache (Redis)."""

import time

from django.core.cache import cache
from django.http import HttpRequest
from django.utils.crypto import salted_hmac

from code_api.errors import DomainError

# Hourly bounds per scope: (per person, site-wide). Each scope counts only its own calls (#501).
# Goal suggestion asks a model for anyone (#595); the problem routes make and check datasets,
# counted together.
BOUNDS = {
    "requests": (20, 500),
    "route-text": (240, 5000),
    "goal-suggestions": (20, 500),
    "problems": (20, 5000),
}


class TooMany(DomainError):
    """More anonymous requests than an hour allows."""

    code, status = "CA0601", 429
    says = "Too many requests; try again later."


def over(key: str, limit: int, seconds: int) -> bool:
    """Count one more under `key` in the current window of `seconds`: whether it passes `limit`."""
    windowed = f"{key}:{int(time.time()) // seconds}"
    cache.add(windowed, 0, timeout=seconds + 100)
    return cache.incr(windowed) > limit


def client_address(request: HttpRequest) -> str:
    """The caller's address. nginx appends the address it saw to X-Forwarded-For, so only the
    last entry is trusted; the API is reached only through nginx (compose.yaml publishes no API
    port). Without the header (runserver), the socket's address."""
    forwarded = str(request.META.get("HTTP_X_FORWARDED_FOR", ""))
    return forwarded.rsplit(",", 1)[-1].strip() or str(request.META.get("REMOTE_ADDR", ""))


def limit(request: HttpRequest, scope: str) -> None:
    """One more anonymous call under `scope`, refused past its bounds. The address is kept only as
    a salted hash."""
    person, site = BOUNDS[scope]
    address = salted_hmac(scope, client_address(request), algorithm="sha256").hexdigest()
    if over(f"{scope}:{address}", person, 3600) or over(f"{scope}:all", site, 3600):
        raise TooMany()
