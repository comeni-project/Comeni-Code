"""The one door to models (M5.1 spec, M5G.1). `call` resolves the site, checks its cap, calls
LiteLLM through `transport` (which tests replace), records the call without its text, and answers
a `Reply` or a `Refused`; a failure is never an exception the caller must know about."""

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ValidationError

from code_api.accounts.services import User
from code_api.ai.connections import TEST_TIMEOUT, ready
from code_api.ai.models import AICall
from code_api.ai.resolve import CHATGPT_PREFIX, Refused, Route, cap_of, resolve
from code_api.ai.sites import site as declared
from code_api.jobs.services import Job

DEFAULT_TIMEOUT = 60
# LiteLLM fills a missing key from the host (`api_key or … get_secret("OPENAI_API_KEY")`), so a
# route without one is given this placeholder: a self-hosted server ignores it, and no host key
# is ever sent anywhere (M5G.1). A ChatGPT plan answers by its token and takes none.
NO_KEY = "none"
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


@dataclass(frozen=True)
class Completion:
    text: str
    tokens_in: int
    tokens_out: int
    cost: Decimal | None


@dataclass(frozen=True)
class Reply:
    text: str
    value: BaseModel | None
    call_id: int


Transport = Callable[[Route, list[dict[str, str]]], Completion]


def litellm_transport(route: Route, messages: list[dict[str, str]]) -> Completion:
    """LiteLLM, always told the key and endpoint, so it never reads them from the host (M5G.1)."""
    import litellm

    asked: dict[str, Any] = {
        "model": route.model,
        "messages": messages,
        "api_key": (
            route.api_key.reveal()
            if route.api_key is not None
            else None
            if route.model.startswith(CHATGPT_PREFIX)
            else NO_KEY
        ),
        "api_base": route.api_base,
        "timeout": route.timeout or DEFAULT_TIMEOUT,
    }
    if route.temperature is not None:
        asked["temperature"] = route.temperature
    if route.reasoning_effort:
        asked["reasoning_effort"] = route.reasoning_effort
    answer = litellm.completion(**asked)
    usage = getattr(answer, "usage", None)
    try:
        cost = litellm.completion_cost(completion_response=answer)
    except Exception:  # noqa: BLE001 — a plan or a local server has no price
        cost = None
    return Completion(
        text=answer.choices[0].message.content or "",
        tokens_in=getattr(usage, "prompt_tokens", 0) or 0,
        tokens_out=getattr(usage, "completion_tokens", 0) or 0,
        cost=Decimal(str(cost)) if cost else None,
    )


transport: Transport = litellm_transport


def _today() -> datetime:
    now = datetime.now(UTC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def time_for(key: str, calls: int) -> timedelta:
    """How long `calls` calls at a site may take: each within its route's timeout, and a minute
    more for the work around them. Jobs bound a run by it (#583)."""
    route = resolve(key)
    timeout = DEFAULT_TIMEOUT if isinstance(route, Refused) else route.timeout or DEFAULT_TIMEOUT
    return timedelta(seconds=timeout * calls + 60)


def call_settings(route: Route) -> dict[str, Any]:
    """The actual non-secret parameters sent; historical calls without this remain unknown."""
    return {
        "temperature": route.temperature,
        "reasoning_effort": route.reasoning_effort,
        "timeout": route.timeout or DEFAULT_TIMEOUT,
    }


def _record(site: str, by: User | None, route: Route, prompt_id: str, **fields: Any) -> AICall:
    return AICall.objects.create(
        site=site,
        user=by,
        connection_name=route.connection_name,
        model=route.model,
        prompt_id=prompt_id,
        call_settings=call_settings(route),
        **fields,
    )


def _parsed(text: str, reply: type[BaseModel]) -> BaseModel | None:
    fenced = _FENCE.search(text)
    body = fenced.group(1) if fenced else text
    try:
        return reply.model_validate(json.loads(body))
    except ValueError, ValidationError:
        return None


def call(
    site: str,
    messages: list[dict[str, str]],
    *,
    by: User | None,
    prompt_id: str,
    reply: type[BaseModel] | None = None,
    draft: UUID | None = None,
    job: Job | None = None,
) -> Reply | Refused:
    route = resolve(site)
    if isinstance(route, Refused):
        return route
    if declared(site).who == "learners":
        by = None  # a learner's call keeps no identity (M5G.6, #460)
    cap = cap_of(site)
    if cap is not None:
        used = AICall.objects.filter(site=site, outcome="answered", at__gte=_today()).count()
        if used >= cap:
            # A learners' site past its cap writes nothing: anyone may ask it (#595).
            record = None
            if declared(site).who != "learners":
                record = _record(
                    site,
                    by,
                    route,
                    prompt_id,
                    outcome="capped",
                    code="CA0404",
                    draft=draft,
                    job=job,
                )
            calls = "call" if cap == 1 else "calls"
            said = f"{site} reached its cap of {cap} {calls} today."
            return Refused("CA0404", said, None if record is None else record.pk)
    token = ready(route)
    if token is not None:
        record = _record(
            site, by, route, prompt_id, outcome="refused", code=token.code, draft=draft, job=job
        )
        return Refused(token.code, token.sentence, record.pk)
    started = time.monotonic()
    try:
        done = transport(route, messages)
    except Exception as error:  # noqa: BLE001 — the provider's refusal, in its words
        took = round((time.monotonic() - started) * 1000)
        said = str(error)[:500] or type(error).__name__
        record = _record(
            site,
            by,
            route,
            prompt_id,
            outcome="failed",
            code="CA0405",
            duration_ms=took,
            draft=draft,
            job=job,
        )
        return Refused("CA0405", said, record.pk)
    took = round((time.monotonic() - started) * 1000)
    value = None
    if reply is not None:
        value = _parsed(done.text, reply)
        if value is None:
            record = _record(
                site,
                by,
                route,
                prompt_id,
                outcome="refused",
                code="CA0406",
                duration_ms=took,
                tokens_in=done.tokens_in,
                tokens_out=done.tokens_out,
                cost=done.cost,
                draft=draft,
                job=job,
            )
            return Refused("CA0406", "The reply was not in the shape asked for.", record.pk)
    record = _record(
        site,
        by,
        route,
        prompt_id,
        outcome="answered",
        duration_ms=took,
        tokens_in=done.tokens_in,
        tokens_out=done.tokens_out,
        cost=done.cost,
        draft=draft,
        job=job,
    )
    return Reply(done.text, value, record.pk)


TEST_ASK = [{"role": "user", "content": "say ok"}]


def test(route: Route, *, by: User) -> str:
    """A connection's Test: one short call, recorded as every call is, at the default site with
    prompt `connection-test`: "ok", or why not in the provider's words (M5G.3)."""
    route = replace(route, timeout=TEST_TIMEOUT)
    token = ready(route)
    if token is not None:
        return token.sentence
    started = time.monotonic()
    try:
        done = transport(route, TEST_ASK)
    except Exception as error:  # noqa: BLE001 — the provider's words
        _record("default", by, route, "connection-test", outcome="failed", code="CA0405")
        return str(error)[:300] or type(error).__name__
    _record(
        "default",
        by,
        route,
        "connection-test",
        outcome="answered",
        tokens_in=done.tokens_in,
        tokens_out=done.tokens_out,
        cost=done.cost,
        duration_ms=round((time.monotonic() - started) * 1000),
    )
    return "ok"
