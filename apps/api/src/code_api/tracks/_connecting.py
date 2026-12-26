"""Snapshot-bound connecting text; the weaver and node bodies stay deterministic."""

import hashlib
import json
from datetime import timedelta
from importlib.resources import files
from typing import Any
from uuid import UUID

from celery import shared_task
from django.db import transaction
from django.utils import timezone
from pydantic import BaseModel, ConfigDict, Field

from code_api.ai import services as ai
from code_api.ai import services as gateway
from code_api.ai.services import Refused
from code_api.content import services as reads
from code_api.content.schemas import RouteOut
from code_api.errors import DomainError
from code_api.jobs import services as lifecycle
from code_api.jobs.services import Job
from code_api.tracks._writing import _generated
from code_api.tracks.models import ConnectingText, RouteBundle
from code_weaver.weave import UnknownGoal

MAX_STOPS = 40
# A failed generation is asked again after RETRY (a stuck one is its job's: part 9 spec, J4).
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


def held(identity: UUID) -> RouteBundle:
    """The bundle a route names, locked for the caller's transaction (its own row only)."""
    found = RouteBundle.objects.select_for_update(of=("self",)).filter(public_id=identity).first()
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


@shared_task(name="code_api.tracks._connecting.connect_route", soft_time_limit=90, time_limit=100)
def connect_route(identity: str) -> None:
    generate(identity)


def enqueue(identity: str) -> None:
    connect_route.delay(identity)


def _send(identity: str) -> None:
    try:
        enqueue(identity)
    except Exception:  # noqa: BLE001 — broker failures leave routes usable without optional text
        bundle = RouteBundle.objects.select_related("job").get(public_id=identity)
        lifecycle.fail_unclaimed(bundle.job, "CA0602", "The connecting text could not be queued.")


@transaction.atomic
def request(goals: list[str], *, retry: bool = False) -> RouteBundle:
    """The route's one bundle; a failed generation is asked again after RETRY, or now on `retry`."""
    try:
        value = snapshot(goals)
    except UnknownGoal as gone:
        raise GoalGone() from gone
    found = RouteBundle.objects.filter(fingerprint=digest(value)).first()
    if found is not None:
        bundle = (
            RouteBundle.objects.select_for_update(of=("self",))
            .select_related("job")
            .get(pk=found.pk)
        )
        due = retry or bundle.job.created_at < timezone.now() - RETRY
        # A route refused for its size has no texts and is never asked again.
        if due and bundle.state in {"refused", "failed"} and bundle.connecting_texts.exists():
            # A retry is a new job; the last is kept (part 9 spec, J4).
            bundle.job = lifecycle.start("connecting-text", by=None, attempt=bundle.job.attempt + 1)
            bundle.save(update_fields=["job"])
            transaction.on_commit(lambda: _send(str(bundle.public_id)))
        return bundle
    bundle = RouteBundle.objects.create(
        fingerprint=digest(value), snapshot=value, job=lifecycle.start("connecting-text", by=None)
    )
    if len(value["stops"]) > MAX_STOPS or not value["stops"]:
        # Refused for its size without a call: its run ends before it starts.
        ai.claim(bundle.job)
        lifecycle.finish(bundle.job, Job.State.REFUSED, "CA0602")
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
    """A worker's run: the bundle's latest job claimed once (part 9 spec, J4)."""
    bundle = RouteBundle.objects.select_related("job").filter(public_id=identity).first()
    if bundle is None or not ai.claim(bundle.job):
        return
    prompt = files("code_api.ai.prompts").joinpath("connecting-text.v1.txt").read_text()
    result = gateway.call(
        "connecting-text",
        [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": json.dumps([item.context for item in bundle.connecting_texts.all()]),
            },
        ],
        by=None,
        prompt_id="connecting-text@1",
        reply=BundleReply,
        job=bundle.job,
    )
    if isinstance(result, Refused) or not isinstance(result.value, BundleReply):
        code = result.code if isinstance(result, Refused) else "CA0602"
        lifecycle.finish(bundle.job, Job.State.REFUSED, code)
        return
    values = {item.key: item.text.strip() for item in result.value.texts}
    expected = set(bundle.connecting_texts.values_list("key", flat=True))
    if (
        set(values) != expected
        or len(values) != len(result.value.texts)
        or any(not text for text in values.values())
    ):
        lifecycle.finish(bundle.job, Job.State.REFUSED, "CA0602")
        return
    with transaction.atomic():
        if not lifecycle.finish_if_running(bundle.job, Job.State.SUCCEEDED):
            return  # stuck meanwhile: a later generation writes the texts
        _generated(bundle, values)
