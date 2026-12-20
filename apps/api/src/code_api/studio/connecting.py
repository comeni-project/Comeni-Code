"""Snapshot-bound connecting text; the weaver and node bodies stay deterministic."""

import hashlib
import json
from datetime import timedelta
from importlib.resources import files
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from pydantic import BaseModel, ConfigDict, Field

from code_api.ai import gateway
from code_api.ai.resolve import Refused
from code_api.content import reads
from code_api.content.schemas import RouteOut
from code_api.errors import DomainError
from code_api.studio.models import ConnectingText, RouteBundle
from code_weaver.weave import UnknownGoal

MAX_STOPS = 40
# A generation no worker finished in this time has failed; a failed one is asked again after RETRY.
STUCK = timedelta(minutes=2)
RETRY = timedelta(minutes=15)


class TextReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(max_length=240)
    text: str = Field(min_length=1, max_length=1000)


class BundleReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texts: list[TextReply] = Field(max_length=80)


def snapshot(goals: list[str]) -> dict[str, Any]:
    return frozen(reads.route(sorted(set(goals)), []))


def frozen(route: RouteOut) -> dict[str, Any]:
    """What connecting text is bound to: the goals and each stop's claim on the full route.

    Nothing known: one bundle serves every learner with these goals, and holds no learner's state
    (decisions spec D1).
    """
    return {
        "goals": sorted(route.goals),
        "stops": [
            {"id": stop.id, "title": stop.title, "claim": stop.claim} for stop in route.stops
        ],
    }


def digest(value: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class NoSuchBundle(DomainError):
    code, status = "CA0602", 404
    says = "No connecting-text bundle has that id."


class GoalGone(DomainError):
    code, status = "CA0602", 404
    says = "A route goal is no longer in the index."


def get(identity: UUID) -> RouteBundle:
    found = RouteBundle.objects.filter(public_id=identity).first()
    if found is None:
        raise NoSuchBundle()
    return found


def current(bundle: RouteBundle) -> bool:
    return matches(bundle, *woven([bundle]))


def woven(bundles: list[RouteBundle]) -> list[RouteOut | None]:
    """Each bundle's route as the index weaves it now, over one load of the index."""
    return reads.routes([(sorted(set(bundle.snapshot["goals"])), []) for bundle in bundles])


def matches(bundle: RouteBundle, route: RouteOut | None) -> bool:
    """Whether `route`, woven now, is still the one the bundle's text was written for."""
    return route is not None and digest(frozen(route)) == bundle.fingerprint


def state(bundle: RouteBundle) -> str:
    """The bundle's state as a reader sees it: a stuck generation has failed. Reads never write."""
    since = bundle.started_at if bundle.state == "running" else bundle.queued_at
    stuck = since is not None and since < timezone.now() - STUCK
    return "failed" if bundle.state in {"queued", "running"} and stuck else bundle.state


def contexts(value: dict[str, Any]) -> list[dict[str, Any]]:
    stops = value["stops"]
    goals = [stop for stop in stops if stop["id"] in value["goals"]]
    items = [{"key": "introduction", "kind": "introduction", "claims": stops, "goals": goals}]
    for at, stop in enumerate(stops):
        items.append({"key": f"why/{stop['id']}", "kind": "why", "claims": [stop], "goals": goals})
        if at:
            previous = stops[at - 1]
            items.append(
                {
                    "key": f"bridge/{previous['id']}/{stop['id']}",
                    "kind": "bridge",
                    "claims": [previous, stop],
                    "goals": goals,
                }
            )
    return items


def enqueue(identity: str) -> None:
    from code_api.studio.tasks import connect_route

    connect_route.delay(identity)


def _send(identity: str) -> None:
    try:
        enqueue(identity)
    except Exception:  # noqa: BLE001 — broker failures leave routes usable without optional text
        RouteBundle.objects.filter(public_id=identity, state="queued").update(
            state="failed", code="CA0602"
        )


@transaction.atomic
def request(goals: list[str], *, retry: bool = False) -> RouteBundle:
    """The route's one bundle; a failed generation is asked again after RETRY, or now on `retry`."""
    try:
        value = snapshot(goals)
    except UnknownGoal as gone:
        raise GoalGone() from gone
    bundle, made = RouteBundle.objects.get_or_create(
        fingerprint=digest(value), defaults={"snapshot": value}
    )
    if not made:
        bundle = RouteBundle.objects.select_for_update().get(pk=bundle.pk)
        due = retry or bundle.queued_at < timezone.now() - RETRY
        # A route refused for its size has no texts and is never asked again.
        if due and state(bundle) in {"refused", "failed"} and bundle.texts.exists():
            bundle.state, bundle.code = "queued", ""
            bundle.queued_at, bundle.started_at = timezone.now(), None
            bundle.save(update_fields=["state", "code", "queued_at", "started_at"])
            transaction.on_commit(lambda: _send(str(bundle.public_id)))
    elif len(value["stops"]) > MAX_STOPS or not value["stops"]:
        bundle.state = "refused"
        bundle.code = "CA0602"
        bundle.save(update_fields=["state", "code"])
    else:
        ConnectingText.objects.bulk_create(
            [
                ConnectingText(bundle=bundle, key=item["key"], kind=item["kind"], context=item)
                for item in contexts(value)
            ]
        )
        transaction.on_commit(lambda: _send(str(bundle.public_id)))
    return bundle


def generate(identity: str) -> None:
    with transaction.atomic():
        bundle = (
            RouteBundle.objects.select_for_update()
            .filter(public_id=identity, state="queued")
            .first()
        )
        if bundle is None:
            return
        bundle.state, bundle.started_at = "running", timezone.now()
        bundle.save(update_fields=["state", "started_at"])
    prompt = files("code_api.ai.prompts").joinpath("connecting-text.v1.txt").read_text()
    result = gateway.call(
        "connecting-text",
        [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps([item.context for item in bundle.texts.all()])},
        ],
        by=None,
        prompt_id="connecting-text@1",
        reply=BundleReply,
    )
    if isinstance(result, Refused) or not isinstance(result.value, BundleReply):
        bundle.state = "refused"
        bundle.code = result.code if isinstance(result, Refused) else "CA0602"
        bundle.save(update_fields=["state", "code"])
        return
    values = {item.key: item.text.strip() for item in result.value.texts}
    expected = set(bundle.texts.values_list("key", flat=True))
    if (
        set(values) != expected
        or len(values) != len(result.value.texts)
        or any(not text for text in values.values())
    ):
        bundle.state, bundle.code = "refused", "CA0602"
        bundle.save(update_fields=["state", "code"])
        return
    with transaction.atomic():
        for item in bundle.texts.all():
            item.text, item.origin = values[item.key], "model"
            item.state = "ready"
            item.flags = ["Contains an external link"] if "http" in item.text.lower() else []
            item.save(update_fields=["text", "state", "flags", "origin"])
        bundle.state, bundle.call_id = "ready", result.call_id
        bundle.save(update_fields=["state", "call"])
