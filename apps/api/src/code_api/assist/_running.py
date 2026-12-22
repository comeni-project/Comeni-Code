"""A proposal's run on a worker: its job claimed once, the call, the judge, a redraft (part 9)."""

from typing import Any

from celery import shared_task
from django.db import transaction

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.ai import gateway
from code_api.ai.evaluation import (
    RUBRICS,
    EvaluationAnswer,
)
from code_api.ai.evaluation import (
    checked as checked_score,
)
from code_api.ai.evaluation import (
    messages as evaluation_messages,
)
from code_api.ai.models import AICall, SiteSetting
from code_api.ai.resolve import Refused
from code_api.ai.resolve import resolve as route_for
from code_api.assist._edits import (
    add_candidate,
    candidate_edit,
    figure_text,
    payload,
)
from code_api.assist._refusals import (
    BadSource,
    ModelRefused,
    ProposalClosed,
    model_values,
)
from code_api.assist._replay import Replay, replay
from code_api.assist._sites import EVALUATION_PROMPT, NEW_FIGURE, SITES, validate
from code_api.assist.models import DraftProposal, DraftScore
from code_api.assist.schemas import DraftAnswer
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, Revision
from code_api.errors import DomainError
from code_api.jobs import lifecycle
from code_api.jobs.models import Job
from code_schema import Node
from code_schema.edits import Edit
from code_schema.provenance import digest


@shared_task(name="code_api.assist._running.draft_with_ai")
def draft_with_ai(public_id: str) -> None:
    run(public_id)


def enqueue(identity: str) -> None:
    draft_with_ai.delay(identity)


def _send(identity: str) -> None:
    try:
        enqueue(identity)
    except Exception:
        proposal = DraftProposal.objects.select_related("job").get(public_id=identity)
        lifecycle.fail_unclaimed(
            proposal.job,
            "CA0505",
            "Drafting could not be queued. Ask again when the worker is available.",
        )


def _candidate_edit(proposal: DraftProposal, node: Node, value: dict[str, Any]) -> Edit:
    if proposal.kind == "resource":
        if set(value) != {"candidate_id"}:
            raise BadSource("Select a declared candidate id.")
        candidate = next((c for c in proposal.candidates if c["id"] == value["candidate_id"]), None)
        if candidate is None:
            raise BadSource("The resource was not among this request's candidates.")
        return add_candidate(node, {k: v for k, v in candidate.items() if k != "id"})
    return candidate_edit(node, proposal.target, value)


def _candidate_node(proposal: DraftProposal, node: Node, value: dict[str, Any]) -> Node:
    return _candidate_edit(proposal, node, value).run(node)


def replayed(proposal: DraftProposal, node: Node, value: dict[str, Any]) -> Replay:
    current = proposal.context["current"]
    public = proposal.base_revision.provenance
    binding = None if public is None else public.items.get(proposal.target)
    if proposal.kind == "resource" or binding is None:
        return Replay(value, [])
    identity = binding.baseline or (binding.receipts[-1] if len(binding.receipts) == 1 else None)
    parent = (
        DraftProposal.objects.filter(public_id=identity, outcome="accepted").first()
        if identity
        else None
    )
    if (
        parent is None
        or parent.raw is None
        or parent.draft.node_id != proposal.draft.node_id
        or parent.kind != proposal.kind
    ):
        return Replay(
            current,
            [
                {
                    "path": "",
                    "base": None,
                    "human": current,
                    "model": value,
                    "base_present": False,
                    "human_present": True,
                    "model_present": True,
                    "reason": "The AI baseline is unavailable or combines several origins.",
                    "code": "CA0504",
                }
            ],
        )
    return replay(parent.raw["value"], current, value)


def _fail(proposal: DraftProposal, error: DomainError) -> None:
    """A claimed run refused: its job says why; its findings are the proposal's."""
    findings = [problem.model_dump() for problem in error.body().problems]
    with transaction.atomic():
        if lifecycle.finish_if_running(proposal.job, Job.State.REFUSED, error.code, error.detail):
            DraftProposal.objects.filter(pk=proposal.pk).update(findings=findings)


def _evaluate(
    proposal: DraftProposal, node: Node, candidate: dict[str, Any], *, by: User
) -> tuple[dict[str, Any] | None, int | None, str]:
    rubric = RUBRICS[proposal.kind]
    public_sources = [
        {key: source[key] for key in ("title", "url", "licence") if source.get(key)}
        for source in proposal.sources
        if source.get("public")
    ]
    if proposal.kind == "resource" and candidate.get("candidate_id"):
        found = next(
            (item for item in proposal.candidates if item["id"] == candidate["candidate_id"]), None
        )
        if found is None:
            return None, None, "The selected resource is not in this proposal."
        candidate = {key: value for key, value in found.items() if key != "id"}
        public_sources.append(
            {key: candidate[key] for key in ("title", "url", "licence") if candidate.get(key)}
        )
    messages = evaluation_messages(
        rubric=rubric,
        title=node.title,
        claim=node.claim,
        level=node.level.value,
        candidate=candidate,
        public_sources=public_sources,
    )
    reply = gateway.call(
        "block-evaluation",
        messages,
        by=by,
        prompt_id=EVALUATION_PROMPT,
        reply=EvaluationAnswer,
        draft=proposal.draft.public_id,
        job=proposal.job,
    )
    if isinstance(reply, Refused):
        return None, reply.call_id, reply.sentence
    assert isinstance(reply.value, EvaluationAnswer)
    try:
        return checked_score(reply.value, rubric), reply.call_id, ""
    except ValueError as error:
        return None, reply.call_id, str(error)


def _draft_again(
    proposal: DraftProposal, *, by: User, critique: str
) -> tuple[DraftAnswer | None, int | None, str]:
    import json

    messages = [dict(message) for message in proposal.context["messages"]]
    user_message = json.loads(messages[-1]["content"])
    user_message["judge_feedback"] = critique
    messages[-1]["content"] = json.dumps(user_message, ensure_ascii=False, allow_nan=False)
    reply = gateway.call(
        SITES[proposal.kind],
        messages,
        by=by,
        prompt_id=proposal.prompt_id,
        reply=DraftAnswer,
        draft=proposal.draft.public_id,
        job=proposal.job,
    )
    if isinstance(reply, Refused):
        return None, reply.call_id, reply.sentence
    assert isinstance(reply.value, DraftAnswer)
    return reply.value, reply.call_id, ""


def _save_score(proposal: DraftProposal, revision: Revision, target: str) -> None:
    final = next(
        (attempt for attempt in reversed(proposal.evaluations) if attempt.get("score")), None
    )
    if final is None:
        return
    call_id = final.get("judge_call_id")
    call = AICall.objects.filter(pk=call_id).first()
    if call is None:
        return
    DraftScore.objects.update_or_create(
        proposal=proposal,
        defaults={
            "draft": proposal.draft,
            "revision": revision,
            "call": call,
            "target": target,
            "content_digest": digest(final["score_value"]),
            "rubric_version": final["score"]["version"],
            "overall": final["score"]["overall"],
            "parts": final["score"]["parts"],
            "judge_model": call.model,
            "judge_settings": call.call_settings,
        },
    )


def run(identity: str) -> None:
    """A worker's run of one proposal: its job claimed once, so a second delivery, a discarded
    proposal or a stuck job does nothing (part 9 spec, J4)."""
    proposal = DraftProposal.objects.select_related("job").filter(public_id=identity).first()
    if proposal is None or proposal.outcome:
        return
    route = route_for(SITES[proposal.kind])
    runs = None
    if not isinstance(route, Refused):
        # A draft, a judge and up to `rounds` redrafts, each within the route's timeout.
        setting = SiteSetting.objects.filter(site="block-evaluation").first()
        rounds = 1 if setting is None else setting.max_redrafts
        runs = gateway.time_for(SITES[proposal.kind], 2 * rounds + 2)
    if not lifecycle.claim(proposal.job, runs=runs):
        return
    if (
        proposal.requested_by is None
        or not proposal.requested_by.is_active
        or not proposal.requested_by.can_act_as(Role.AUTHOR)
        or proposal.draft.state != Draft.State.OPEN
    ):
        _fail(proposal, ProposalClosed("The requester or draft is no longer available."))
        return
    if isinstance(route, Refused):
        _fail(proposal, ModelRefused(route.code, route.sentence))
        return
    try:
        _propose(proposal)
    except DomainError as error:
        if proposal.call_id:
            DraftProposal.objects.filter(pk=proposal.pk).update(call_id=proposal.call_id)
        _fail(proposal, error)


@model_values()
def _propose(proposal: DraftProposal) -> None:
    """Ask, judge, redraft and replay a claimed proposal, until it is ready or refused."""
    assert proposal.requested_by is not None  # `run` claims none without its requester
    node = drafts.readable(proposal.draft, proposal.base_revision)
    reply = gateway.call(
        SITES[proposal.kind],
        proposal.context["messages"],
        by=proposal.requested_by,
        prompt_id=proposal.prompt_id,
        reply=DraftAnswer,
        draft=proposal.draft.public_id,
        job=proposal.job,
    )
    if isinstance(reply, Refused):
        if reply.call_id is not None:
            DraftProposal.objects.filter(pk=proposal.pk).update(call_id=reply.call_id)
        _fail(proposal, ModelRefused(reply.code, reply.sentence))
        return
    assert isinstance(reply.value, DraftAnswer)
    proposal.call_id = reply.call_id
    allowed = {s["id"] for s in proposal.sources}
    attempts: list[dict[str, Any]] = []
    setting = SiteSetting.objects.filter(site="block-evaluation").first()
    minimum = 3 if setting is None else setting.minimum_score
    max_redrafts = 1 if setting is None else setting.max_redrafts
    current_answer = reply.value
    current_call_id = reply.call_id
    stop_detail = ""
    for attempt_number in range(max_redrafts + 1):
        if not set(current_answer.source_ids) <= allowed:
            raise BadSource("The reply cited a source outside this request.")
        value = current_answer.value
        score_value = value
        if proposal.kind == "figure":
            figure_text(value, proposal.context["current"]["component"])
            source = value.get("source")
            if (
                source
                and source != proposal.context["current"].get("source")
                and source.get("url") not in {s["url"] for s in proposal.sources if s.get("public")}
            ):
                raise BadSource("The figure cited an unseen source.")
            if proposal.target != NEW_FIGURE:
                score_value = payload(_candidate_node(proposal, node, value), proposal.target)
        else:
            candidate_node = _candidate_node(proposal, node, value)
            validate(proposal.draft, proposal.base_revision, candidate_node)
            if proposal.kind == "resource":
                resource = next(
                    (item for item in proposal.candidates if item["id"] == value["candidate_id"]),
                    None,
                )
                score_value = (
                    {}
                    if resource is None
                    else {key: field for key, field in resource.items() if key != "id"}
                )
            else:
                score_value = payload(candidate_node, proposal.target)
        score, judge_call_id, judge_detail = _evaluate(
            proposal, node, score_value, by=proposal.requested_by
        )
        attempt_record: dict[str, Any] = {
            "number": attempt_number + 1,
            "candidate": value,
            "score_value": score_value,
            "draft_call_id": current_call_id,
            "judge_call_id": judge_call_id,
            "score": score,
            "detail": judge_detail,
        }
        if score is not None and judge_call_id is not None:
            judge_call = AICall.objects.get(pk=judge_call_id)
            attempt_record["judge_model"] = judge_call.model
            attempt_record["judge_settings"] = judge_call.call_settings
        attempts.append(attempt_record)
        proposal.call_id = current_call_id
        proposal.raw = current_answer.model_dump()
        if score is None:
            stop_detail = "The draft is ready, but judging stopped: " + judge_detail
            break
        if score["overall"] >= minimum or attempt_number >= max_redrafts:
            break
        critique = "\n".join(
            f"{name} ({part['score']}/5): {part['reason']}" for name, part in score["parts"].items()
        )
        next_reply, call_id, detail = _draft_again(
            proposal,
            by=proposal.requested_by,
            critique=(
                f"Overall score {score['overall']}/5; improve these rubric parts:\n{critique}"
            ),
        )
        if next_reply is None:
            stop_detail = "The last valid draft is ready; redrafting stopped: " + detail
            break
        assert call_id is not None
        current_answer, current_call_id = next_reply, call_id
    proposal.evaluations = attempts
    merged = replayed(proposal, node, value)
    if not merged.conflicts and proposal.kind != "figure":
        validate(
            proposal.draft,
            proposal.base_revision,
            _candidate_node(proposal, node, merged.value),
        )
    code = merged.conflicts[0].get("code", "CA0503") if merged.conflicts else ""
    detail = (
        "Resolve the human-edit conflicts before applying. " if merged.conflicts else ""
    ) + stop_detail
    with transaction.atomic():
        held = DraftProposal.objects.select_for_update().get(pk=proposal.pk)
        if not lifecycle.finish_if_running(held.job, Job.State.SUCCEEDED, code, detail):
            # Discarded, cancelled or stuck meanwhile: the answer is evidence, never revived.
            if held.call_id is None:
                held.call_id = reply.call_id
                held.save(update_fields=["call"])
            return
        held.call_id, held.raw = proposal.call_id, proposal.raw
        held.evaluations = attempts
        held.candidate, held.conflicts = merged.value, merged.conflicts
        held.save(update_fields=["call", "raw", "candidate", "conflicts", "evaluations"])
