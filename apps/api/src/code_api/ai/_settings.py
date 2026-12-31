"""The AI page's connections and call sites (M5.1 spec, M5G.3–M5G.7; AI kinds spec, A4): what the
page shows, and each change to it. Every change answers the page's whole state, so a save needs
no second read."""

import httpx
from django.conf import settings
from django.utils import timezone

from code_api import secrets
from code_api.accounts.services import User
from code_api.ai import gateway
from code_api.ai.connections import ConnectionKind
from code_api.ai.models import Connection, SiteSetting
from code_api.ai.resolve import ENV_NAME, Refused, Route, env_route, resolve, route_for
from code_api.ai.schemas import (
    AISettingsOut,
    ConnectionChangeIn,
    ConnectionIn,
    ConnectionOut,
    SiteIn,
    SiteOut,
)
from code_api.ai.sites import SITES, Site, site
from code_api.errors import DomainError
from code_api.site import WrittenElsewhere, authoring


class NoSuchConnection(DomainError):
    code, status = "CA0415", 404
    says = "No connection has that id."


class NoSuchSite(DomainError):
    code, status = "CA0413", 404

    def __init__(self, key: str) -> None:
        super().__init__(f"{key} is not a call site.")


class NotAModelName(DomainError):
    code, status = "CA0414", 422

    def __init__(self, model: str, shape: str) -> None:
        super().__init__(f"{model} is not written as {shape}.")


class SetInEnv(DomainError):
    code = "CA0407"
    says = "The default model is set in .env."


class OutOfRange(DomainError):
    code, status = "CA0408", 422


class NotUsable(DomainError):
    """The gateway's own refusal, met while setting a connection up."""

    status = 422

    def __init__(self, refusal: Refused) -> None:
        super().__init__(refusal.sentence)
        self.code = refusal.code


def _shown_key(last4: str) -> str:
    return f"set ····{last4}"


def _connection_out(connection: Connection) -> ConnectionOut:
    said = ConnectionKind.of(connection).status(connection)
    return ConnectionOut(
        id=connection.pk,
        name=connection.name,
        kind=connection.kind,  # type: ignore[arg-type]
        endpoint=connection.endpoint,
        key=_shown_key(connection.key_last4) if connection.key_sealed is not None else None,
        status=said or connection.test_outcome or "untested",
        tested_at=connection.tested_at,
        models=list(connection.models_listed),
        locked=False,
    )


def _env_out(route: Route | None) -> ConnectionOut | None:
    if route is None:
        return None
    key = None if route.api_key is None else _shown_key(route.api_key.reveal()[-4:])
    return ConnectionOut(
        id=0,
        name=ENV_NAME,
        kind="env",
        endpoint=route.api_base or "",
        key=key,
        status="set in .env",
        tested_at=None,
        models=[route.model],
        locked=True,
    )


def _site_out(key: str, rows: dict[str, SiteSetting], env_locked: bool) -> SiteOut:
    declared = site(key)
    row = rows.get(key)
    routed = resolve(key, rows)
    locked = key == "default" and env_locked
    model = row.model if row is not None else ""
    if locked and isinstance(routed, Route):
        model = routed.model
    return SiteOut(
        key=key,
        label=declared.label,
        who=declared.who,
        refused=declared.refused,
        same_as_default=key != "default" and (row is None or row.same_as_default),
        connection=None if row is None else row.connection_id,
        model=model,
        cap=None if row is None else row.cap,
        default_cap=declared.default_cap,
        temperature=None if row is None else row.temperature,
        reasoning_effort="" if row is None else row.reasoning_effort,
        timeout=None if row is None else row.timeout,
        minimum_score=3 if row is None else row.minimum_score,
        max_redrafts=1 if row is None else row.max_redrafts,
        locked=locked,
        problem=routed.sentence if isinstance(routed, Refused) else None,
    )


def used() -> list[Site]:
    """The sites this installation can ever call: none that write where lessons are not written."""
    writing = authoring()
    return [declared for declared in SITES if writing or not declared.writing]


def state() -> AISettingsOut:
    """The page: every connection and every site, the sites' settings read once."""
    env = _env_out(env_route())
    rows = {row.site: row for row in SiteSetting.objects.select_related("connection")}
    connections = [_connection_out(c) for c in Connection.objects.order_by("pk")]
    return AISettingsOut(
        connections=([env] if env is not None else []) + connections,
        sites=[_site_out(s.key, rows, env is not None) for s in used()],
        chatgpt_ready=settings.CODE_AI_CHATGPT_DIR is not None,
    )


def connection(pk: int) -> Connection:
    found = Connection.objects.filter(pk=pk).first()
    if found is None:
        raise NoSuchConnection()
    return found


def _keep_key(row: Connection, key: str | None) -> None:
    if key:
        row.key_sealed, row.key_last4 = secrets.seal(key), key[-4:]


def add(body: ConnectionIn) -> AISettingsOut:
    row = Connection(name=body.name.strip(), kind=body.kind)
    row.endpoint = ConnectionKind.of(row).endpoint(body.endpoint)
    _keep_key(row, body.key)
    row.save()
    return state()


def change(pk: int, body: ConnectionChangeIn) -> AISettingsOut:
    row = connection(pk)
    if body.name is not None:
        row.name = body.name.strip()
    kept = ConnectionKind.of(row).endpoint(body.endpoint or "")
    if body.endpoint is not None and kept:
        row.endpoint = kept
    _keep_key(row, body.key)
    row.test_outcome = ""
    row.save()
    return state()


def remove(pk: int) -> AISettingsOut:
    connection(pk).delete()
    return state()


def test(pk: int, *, by: User) -> AISettingsOut:
    """One short call through the connection's first model, recorded (M5G.3)."""
    row = connection(pk)
    kind = ConnectionKind.of(row)
    outcome = "ok"
    try:
        kind.listed(row)
        # A hosted provider lists no models: try the one a site chose on it (#456).
        chosen = (
            SiteSetting.objects.filter(connection=row).exclude(model="").order_by("site").first()
        )
        model = row.models_listed[0] if row.models_listed else chosen.model if chosen else ""
        model = model or kind.fallback()
        if not model:
            outcome = "no model to try: choose one for a call site"
        else:
            route = route_for(row, model)
            outcome = route.sentence if isinstance(route, Refused) else gateway.test(route, by=by)
            if outcome == "ok":
                kind.tested(row, model)
    except httpx.HTTPError as error:
        outcome = f"not answering: {error}"[:300]
    row.tested_at = timezone.now()
    row.test_outcome = outcome
    row.save()
    return state()


def set_site(key: str, body: SiteIn) -> AISettingsOut:
    if key not in {known.key for known in SITES}:
        raise NoSuchSite(key)
    if site(key) not in used():
        raise WrittenElsewhere()
    if key == "default" and env_route() is not None:
        raise SetInEnv()
    if key == "block-evaluation" and not 1 <= body.minimum_score <= 5:
        raise OutOfRange("The minimum score must be from 1 to 5.")
    if key == "block-evaluation" and not 0 <= body.max_redrafts <= 3:
        raise OutOfRange("The redraft limit must be from 0 to 3.")
    chosen = None
    if (not body.same_as_default or key == "default") and body.connection is not None:
        chosen = connection(body.connection)
        refused = ConnectionKind.of(chosen).refusal(chosen, body.model)
        if isinstance(refused, str):
            raise NotAModelName(body.model, refused)
        if refused is not None:
            raise NotUsable(refused)
    same_as_default = body.same_as_default and key != "default"
    model = "" if same_as_default else body.model
    previous = SiteSetting.objects.filter(site=key).first()
    changed_model = previous is not None and (
        previous.same_as_default,
        previous.connection_id,
        previous.model,
    ) != (same_as_default, None if chosen is None else chosen.pk, model)
    SiteSetting.objects.update_or_create(
        site=key,
        defaults={
            "same_as_default": same_as_default,
            "connection": chosen,
            "model": model,
            "cap": body.cap,
            # Settings belong to the selected model, including typed hosted models (#463).
            "temperature": None if changed_model else body.temperature,
            "reasoning_effort": "" if changed_model else body.reasoning_effort,
            "timeout": None if changed_model else body.timeout,
            "minimum_score": body.minimum_score if key == "block-evaluation" else 3,
            "max_redrafts": body.max_redrafts if key == "block-evaluation" else 1,
        },
    )
    return state()
