"""Bounded outline proposals and human mapping into Requests, never directly into content."""

import json
from importlib.resources import files
from typing import Any, Literal
from urllib.parse import urlparse
from uuid import UUID

from celery import shared_task
from django.db import transaction
from pydantic import BaseModel, ConfigDict, Field

from code_api.accounts.services import Role, User, active
from code_api.ai import services as ai
from code_api.ai import services as gateway
from code_api.ai.services import PartScore, Refused
from code_api.content import services as content
from code_api.content import services as live
from code_api.errors import DomainError
from code_api.jobs import services as lifecycle
from code_api.jobs.services import Job
from code_api.requests._intake import open_request
from code_api.requests.models import RequestType, SkeletonImport
from code_api.requests.targets import (
    NeedKey,
    NeedTarget,
    NodeTarget,
    StubKey,
    StubTarget,
    need_target,
    score_key,
)
from code_graph import rings
from code_schema import Level

SOURCES = {
    "college-board": ("apcentral.collegeboard.org",),
    "openstax": ("openstax.org",),
    "galaxy-training": ("training.galaxyproject.org",),
    "carpentries": (
        "carpentries.org",
        "swcarpentry.github.io",
        "datacarpentry.github.io",
        "librarycarpentry.org",
    ),
}


class SkeletonError(DomainError):
    """An import or a mapping that cannot proceed."""

    code = "CA0603"


class NoSuchImport(SkeletonError):
    status = 404
    says = "No skeleton import has that id."


class NeedProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=1000)


class StubProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=100)
    title: str = Field(min_length=1, max_length=240)
    claim: str = Field(min_length=1, max_length=1000)
    region: str = Field(min_length=1, max_length=100)
    level: Level
    needs: list[NeedProposal] = Field(default_factory=list, max_length=4)


class SkeletonReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stubs: list[StubProposal] = Field(min_length=1, max_length=20)


class StubScore(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(max_length=240)
    score: int = Field(ge=1, le=5)
    parts: dict[str, PartScore]
    reason: str = Field(min_length=1, max_length=1000)


class SkeletonScores(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scores: list[StubScore] = Field(max_length=100)


class StubMapping(BaseModel):
    action: Literal["new", "existing", "merge"]
    target: str = Field(default="", max_length=100)


@shared_task(
    name="code_api.requests._skeletons.draft_skeleton", soft_time_limit=290, time_limit=300
)
def draft_skeleton(identity: str) -> None:
    generate(identity)


def enqueue(identity: str) -> None:
    draft_skeleton.delay(identity)


def _send(identity: str) -> None:
    try:
        enqueue(identity)
    except Exception:  # noqa: BLE001 — retain the private import when the broker is down
        made = SkeletonImport.objects.select_related("job").get(public_id=identity)
        lifecycle.fail_unclaimed(made.job, "CA0603", "The outline could not be queued.")


@transaction.atomic
def create(
    *, by: User, kind: str, url: str, version: str, licence: str, outline: str, rights: bool
) -> SkeletonImport:
    user = active(by, Role.AUTHOR, "import an outline")
    try:
        parsed = urlparse(url)
    except ValueError as wrong:
        raise SkeletonError("The outline's link is not a web address.") from wrong
    if (
        kind not in SOURCES
        or parsed.scheme != "https"
        or parsed.hostname not in SOURCES[kind]
        or parsed.username
        or parsed.password
        or not rights
    ):
        raise SkeletonError("Use an allowed outline source and confirm permission to use it.")
    if not version.strip() or len(version) > 240 or not licence.strip() or len(licence) > 240:
        raise SkeletonError("Record the source version and licence (at most 240 characters each).")
    if not outline.strip() or len(outline) > 16000:
        raise SkeletonError("Paste an outline of 1–16,000 characters.")
    context = {
        "nodes": {
            node.id: {"title": node.title, "claim": node.claim[:600]}
            for node in list(live.current().nodes.values())[:100]
        },
        "regions": [region.id for region in content.regions()],
    }
    made = SkeletonImport.objects.create(
        job=lifecycle.start("skeleton", by=user),
        owner=user,
        source_kind=kind,
        source_url=url,
        source_version=version.strip(),
        licence=licence.strip(),
        outline=outline.strip(),
        candidates=context,
    )
    transaction.on_commit(lambda: _send(str(made.public_id)))
    return made


def validate(reply: SkeletonReply, context: dict[str, Any]) -> None:
    ids = {stub.id for stub in reply.stubs}
    if len(ids) != len(reply.stubs):
        raise SkeletonError("The proposal repeats a stub id.")
    edges: dict[str, list[str]] = {}
    for stub in reply.stubs:
        if (
            stub.region not in context["regions"]
            or not stub.title.strip()
            or not stub.claim.strip()
        ):
            raise SkeletonError("A stub needs a registered region, title and claim.")
        targets = [need.target for need in stub.needs]
        if len(set(targets)) != len(targets) or any(not need.reason.strip() for need in stub.needs):
            raise SkeletonError("Needs must be distinct and have reasons.")
        read = [_need(target) for target in targets]
        for target in read:
            if isinstance(target, StubTarget) and target.id in ids and target.id != stub.id:
                continue
            if isinstance(target, NodeTarget) and target.id in context["nodes"]:
                continue
            raise SkeletonError("A proposed need names an unknown or self target.")
        edges[stub.id] = [target.id for target in read if isinstance(target, StubTarget)]
    if rings(edges):
        raise SkeletonError("The proposed needs contain a cycle.")


def _need(target: str) -> NeedTarget:
    try:
        return need_target(target)
    except ValueError:
        raise SkeletonError("A proposed need names an unknown or self target.") from None


def score_keys(reply: SkeletonReply) -> set[str]:
    return {str(StubKey(stub.id)) for stub in reply.stubs} | {
        str(NeedKey(stub.id, _need(need.target))) for stub in reply.stubs for need in stub.needs
    }


def generate(identity: str) -> None:
    """A worker's run: the import's job claimed once (part 9 spec, J4)."""
    made = SkeletonImport.objects.select_related("job").filter(public_id=identity).first()
    if made is None or not ai.claim(made.job):
        return
    prompts = files("code_api.ai.prompts")
    draft_prompt = prompts.joinpath("skeleton-drafting.v1.txt").read_text()
    judge_prompt = prompts.joinpath("skeleton-evaluation.v1.txt").read_text()
    context = {
        "source": {"url": made.source_url, "version": made.source_version, "licence": made.licence},
        "outline": made.outline,
        "graph": made.candidates,
    }
    previous: SkeletonReply | None = None
    scores: list[dict[str, Any]] = []
    calls: list[int] = []
    code = ""
    for attempt in range(2):
        result = gateway.call(
            "skeleton-drafting",
            [
                {"role": "system", "content": draft_prompt},
                {"role": "user", "content": json.dumps({**context, "feedback": scores})},
            ],
            by=made.owner,
            prompt_id="skeleton-drafting@1",
            job=made.job,
            reply=SkeletonReply,
        )
        if isinstance(result, Refused) or not isinstance(result.value, SkeletonReply):
            code = result.code if isinstance(result, Refused) else "CA0603"
            break
        calls.append(result.call_id)
        try:
            validate(result.value, made.candidates)
        except SkeletonError:
            code = "CA0603"
            break
        proposed = result.value
        judge = gateway.call(
            "block-evaluation",
            [
                {"role": "system", "content": judge_prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            **context,
                            "proposal": proposed.model_dump(mode="json"),
                            "expected_keys": sorted(score_keys(proposed)),
                        }
                    ),
                },
            ],
            by=made.owner,
            prompt_id="skeleton-evaluation@1",
            job=made.job,
            reply=SkeletonScores,
        )
        previous = proposed
        scores = []
        if isinstance(judge, Refused) or not isinstance(judge.value, SkeletonScores):
            code = judge.code if isinstance(judge, Refused) else "CA0603"
            break
        calls.append(judge.call_id)
        keys = [score.key for score in judge.value.scores]
        if len(set(keys)) != len(keys) or set(keys) != score_keys(proposed):
            code = "CA0603"
            break
        if any(
            set(score.parts)
            != (
                {"accuracy", "scope", "level"}
                if isinstance(score_key(score.key), StubKey)
                else {"necessity", "reason"}
            )
            for score in judge.value.scores
        ):
            code = "CA0603"
            break
        scores = [{**score.model_dump(), "rubric": "skeleton@1"} for score in judge.value.scores]
        if all(score["score"] >= 4 for score in scores) or attempt == 1:
            break
    made.result = {} if previous is None else previous.model_dump(mode="json")
    made.scores, made.calls = scores, calls
    ending = Job.State.SUCCEEDED if previous is not None else Job.State.REFUSED
    with transaction.atomic():
        if lifecycle.finish_if_running(made.job, ending, code):
            made.save(update_fields=["result", "scores", "calls"])


def skeleton(identity: UUID) -> SkeletonImport:
    """The import a route names."""
    made = SkeletonImport.objects.select_related("job").filter(public_id=identity).first()
    if made is None:
        raise NoSuchImport()
    return made


def held_skeleton(identity: UUID) -> SkeletonImport:
    """The import a route names, locked for the caller's transaction (its own row only)."""
    made = (
        SkeletonImport.objects.select_for_update(of=("self",))
        .select_related("job")
        .filter(public_id=identity)
        .first()
    )
    if made is None:
        raise NoSuchImport()
    return made


@transaction.atomic
def send(
    made: SkeletonImport,
    mappings: dict[str, StubMapping],
    *,
    expected: int,
    by: User,
    note: str,
) -> SkeletonImport:
    """The chosen stubs of an import, locked by the caller (`held_skeleton`), sent as requests."""
    if len(mappings) > 20:
        raise SkeletonError("Choose at most 20 proposed stubs.")
    user = active(by, Role.AUTHOR, "import an outline")
    if made.state != "ready" or made.version != expected:
        raise SkeletonError("This outline changed or is not ready; reload first.")
    if not note.strip() or len(note) > 4000:
        raise SkeletonError("Record a review note before sending to Requests.")
    reply = SkeletonReply.model_validate(made.result)
    stubs = {stub.id: stub for stub in reply.stubs}
    if not mappings or set(mappings) - set(stubs):
        raise SkeletonError("Choose existing proposed stubs.")
    combined = {**made.mappings, **{key: value.model_dump() for key, value in mappings.items()}}
    for key, mapping in mappings.items():
        if key in made.sent:
            if made.mappings.get(key) != mapping.model_dump():
                raise SkeletonError("A sent stub cannot be remapped.")
            continue
        if mapping.action != "new" and mapping.target not in live.current().nodes:
            raise SkeletonError("An existing/merge mapping must name a current indexed node.")
        if mapping.action == "new":
            for need in stubs[key].needs:
                found = _need(need.target)
                if isinstance(found, NodeTarget):
                    if found.id not in live.current().nodes:
                        raise SkeletonError("A prerequisite left the index; remap it.")
                else:
                    target = found.id
                    mapped = combined.get(target)
                    if mapped is None or (
                        mapped["action"] == "new"
                        and target not in mappings
                        and target not in made.sent
                    ):
                        raise SkeletonError(
                            "Select each new prerequisite or map it to an existing node."
                        )
                    if mapped["action"] != "new" and mapped["target"] not in live.current().nodes:
                        raise SkeletonError("A mapped prerequisite left the index; remap it.")
    for key, mapping in mappings.items():
        if key in made.sent:
            continue
        if mapping.action == "new":
            stub = stubs[key]
            # The one way a request is made: a live one with this title is the same request.
            item, _ = open_request(
                stub.title,
                stub.claim,
                kind=RequestType.NODE,
                by=user,
                region=stub.region,
                proposal={
                    "stub": stub.model_dump(mode="json"),
                    "source": {
                        "url": made.source_url,
                        "version": made.source_version,
                        "licence": made.licence,
                    },
                    "scores": made.scores,
                    "mappings": combined,
                    "review_note": note.strip(),
                    "skeleton": str(made.public_id),
                },
            )
            made.sent[key] = str(item.public_id)
    made.mappings = combined
    made.version += 1
    made.save(update_fields=["sent", "mappings", "version"])
    return made
