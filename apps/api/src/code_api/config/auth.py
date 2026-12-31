"""Settings for accounts, derived from `Env` (M4.3 spec, M4A.3).

Functions, not module constants, so a test can derive them from any `Env` without reloading
settings. `settings.py` calls each once.
"""

from typing import Any

from code_api.config.env import Env
from code_api.config.providers import PROVIDERS


def social_providers(env: Env) -> dict[str, Any]:
    """allauth's provider table: every provider in `PROVIDERS`, with its client
    where `.env` sets one (M4S.2); else the Settings page may (settings 2, P5)."""
    table: dict[str, Any] = {}
    for provider in PROVIDERS:
        client_id = getattr(env, provider.client_id)
        secret = getattr(env, provider.secret)
        table[provider.id] = {"SCOPE": list(provider.scope)}
        if client_id is not None and secret is not None:
            table[provider.id]["APPS"] = [
                {"client_id": client_id, "secret": secret.get_secret_value()}
            ]
    return table


def caches(env: Env) -> dict[str, Any]:
    """Redis, shared by every worker, so allauth's rate limits count once for all of them."""
    return {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": env.redis_url.get_secret_value(),
            "KEY_PREFIX": "code",
        }
    }
