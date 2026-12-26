"""Advisory duplicate suggestions; the model cannot change the human queue state."""

import json
from importlib.resources import files
from typing import Literal
from uuid import UUID

from celery import shared_task
from django.db import transaction
from pydantic import BaseModel, ConfigDict, Field

from code_api.ai import services as ai
from code_api.ai import services as gateway
from code_api.ai.services import Refused
from code_api.content import services as live
from code_api.errors import RequestError
from code_api.jobs import services as lifecycle
from code_api.jobs.services import Job
from code_api.requests.models import ContentRequest


class GroupSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["request", "node"]
    target: str = Field(max_length=200)
    reason: str = Field(min_length=1, max_length=1000)


class GroupReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suggestions: list[GroupSuggestion] = Field(max_length=3)


@shared_task(name="code_api.requests._grouping.group_request", soft_time_limit=90, time_limit=100)
def group_request(identity: str) -> None:
    generate(identity)


def enqueue(identity: str) -> None:
    group_request.delay(identity)


def schedule(item: ContentRequest) -> None:
    """A look for duplicates asked for: a new job, its attempt counted (part 9 spec, J4)."""
    attempt = 1
    if item.grouping_job is not None:
        attempt = item.grouping_job.attempt + 1
        lifecycle.cancel(item.grouping_job)  # one still queued is not left to go stuck (#583)
    job = lifecycle.start("request-grouping", by=None, attempt=attempt)
    item.grouping_job = job
    item.save(update_fields=["grouping_job"])
    identity = str(item.public_id)

    def send() -> None:
        try:
            enqueue(identity)
        except Exception:  # noqa: BLE001 — duplicate grouping is advisory, never a queue prerequisite
            lifecycle.fail_unclaimed(job, "CA0600", "Grouping could not be queued.")

    transaction.on_commit(send)


def generate(identity: str) -> None:
    source = (
        ContentRequest.objects.select_related("grouping_job")
        .filter(public_id=identity, state__in=["requested", "snoozed"])
        .first()
    )
    if source is None or source.grouping_job is None or not ai.claim(source.grouping_job):
        return
    job = source.grouping_job
    other = {
        str(item.public_id): {"title": item.title, "description": item.description[:600]}
        for item in ContentRequest.objects.filter(
            state__in=["requested", "snoozed", "accepted", "implementing"]
        )
        .exclude(pk=source.pk)
        .order_by("-pk")[:20]
    }
    nodes = {
        node.id: {"title": node.title, "claim": node.claim[:600]}
        for node in list(live.current().nodes.values())[:100]
    }
    prompt = files("code_api.ai.prompts").joinpath("request-grouping.v1.txt").read_text()
    result = gateway.call(
        "request-grouping",
        [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "request": {
                            "title": source.title,
                            "description": source.description[:1000],
                        },
                        "requests": other,
                        "nodes": nodes,
                    }
                ),
            },
        ],
        by=None,
        prompt_id="request-grouping@1",
        reply=GroupReply,
        job=job,
    )
    suggestions = []
    ending = Job.State.REFUSED
    if not isinstance(result, Refused) and isinstance(result.value, GroupReply):
        used = set()
        for proposed in result.value.suggestions:
            key = (proposed.kind, proposed.target)
            if (
                proposed.target not in (other if proposed.kind == "request" else nodes)
                or key in used
            ):
                continue
            used.add(key)
            suggestions.append(
                {
                    **proposed.model_dump(),
                    "title": (other if proposed.kind == "request" else nodes)[proposed.target][
                        "title"
                    ],
                }
            )
        ending = Job.State.SUCCEEDED
    code = result.code if isinstance(result, Refused) else ""
    with transaction.atomic():
        if ending == Job.State.SUCCEEDED:
            written = ContentRequest.objects.filter(
                pk=source.pk, version=source.version, state__in=["requested", "snoozed"]
            ).update(suggestions=suggestions)
            if not written:  # it changed while it was grouped: these suggestions are for another
                ending, code = Job.State.FAILED, "CA0600"
        if not lifecycle.finish_if_running(job, ending, code):
            transaction.set_rollback(True)  # past its deadline or cancelled: nothing it found stays


def regroup(identity: UUID) -> ContentRequest:
    """Look for duplicates again, for a request still awaiting triage; one already running goes
    on."""
    with transaction.atomic():
        item = (
            ContentRequest.objects.select_for_update()
            .filter(public_id=identity, state__in=["requested", "snoozed"])
            .first()
        )
        if item is None:
            raise RequestError("Choose a request still awaiting triage.")
        if item.grouping_state != "running":
            schedule(item)
    return item
