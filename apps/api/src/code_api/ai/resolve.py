"""A call site to a model, or why there is none (M5.1 spec, M5G.3, M5G.5). `.env`'s model is the
default, locked; a site follows the default unless it names its own; with no connection there is
no model, and the gateway calls nothing."""

from collections.abc import Mapping

from django.conf import settings

from code_api.ai import secrets
from code_api.ai.connections import ConnectionKind
from code_api.ai.models import Connection, SiteSetting
from code_api.ai.routes import CHATGPT_PREFIX, ENV_NAME, NO_MODEL, Refused, Route
from code_api.ai.sites import site


def env_route() -> Route | None:
    """`.env`'s connection: CODE_AI_MODEL, with its key and endpoint, locked (M5G.3)."""
    model: str | None = settings.CODE_AI_MODEL
    if model is None:
        return None
    key: str | None = settings.CODE_AI_API_KEY
    return Route(
        ENV_NAME,
        "env",
        model,
        None if key is None else secrets.Hidden(key),
        settings.CODE_AI_BASE_URL,
    )


def route_for(connection: Connection, model: str) -> Route | Refused:
    """A connection and a model as a route, or why it cannot be one: its kind's (A2)."""
    return ConnectionKind.of(connection).route(connection, model)


def _tuned(route: Route, setting: SiteSetting | None) -> Route:
    if setting is None:
        return route
    return Route(
        route.connection_name,
        route.kind,
        route.model,
        route.api_key,
        route.api_base,
        setting.temperature,
        setting.reasoning_effort,
        setting.timeout,
    )


def resolve(key: str, rows: Mapping[str, SiteSetting] | None = None) -> Route | Refused:
    """The site's route; a KeyError for an undeclared site. `rows` are every site's settings with
    their connections, when the caller has them (the AI page reads them once)."""
    site(key)
    setting = (
        rows.get(key)
        if rows is not None
        else SiteSetting.objects.select_related("connection").filter(site=key).first()
    )
    if key == "default":
        locked = env_route()
        if locked is not None:
            return _tuned(locked, setting)
    elif setting is None or setting.same_as_default:
        default = resolve("default", rows)
        return default if isinstance(default, Refused) else _tuned(default, setting)
    if setting is None or (setting.connection is None and not setting.model):
        return NO_MODEL
    if setting.connection is None:
        return Refused("CA0400", f"{site(key).label}'s connection was removed: choose a model.")
    route = route_for(setting.connection, setting.model)
    return route if isinstance(route, Refused) else _tuned(route, setting)


def cap_of(key: str) -> int | None:
    setting = SiteSetting.objects.filter(site=key).first()
    if setting is not None and setting.cap is not None:
        return setting.cap
    return site(key).default_cap


def ai_configured() -> bool:
    """Whether any model can be reached: .env's, or a connection. False when the database cannot
    say: the health page's other checks report that."""
    if env_route() is not None:
        return True
    try:
        return Connection.objects.exists()
    except Exception:  # noqa: BLE001 — the database check says why
        return False


__all__ = [
    "CHATGPT_PREFIX",
    "ENV_NAME",
    "NO_MODEL",
    "Refused",
    "Route",
    "ai_configured",
    "cap_of",
    "env_route",
    "resolve",
    "route_for",
]
