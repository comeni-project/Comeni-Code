"""Private proposals: one claimed call, explicit acceptance, normal transactional draft saves."""

import hashlib
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit

import yaml
from django.db import transaction

from code_api.accounts.access import active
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
from code_api.codec import as_json
from code_api.content import live
from code_api.errors import DomainError
from code_api.jobs import lifecycle
from code_api.jobs.models import Job
from code_api.studio import drafts
from code_api.studio.ai_context import build_messages
from code_api.studio.ai_edits import (
    add_candidate,
    candidate_edit,
    checked,
    figure_text,
    payload,
    target_of,
)
from code_api.studio.ai_refusals import (
    BadSource,
    CopyChanged,
    InvalidEdit,
    ModelRefused,
    ProposalClosed,
    Unresolved,
    WrongTarget,
    model_values,
)
from code_api.studio.ai_replay import Replay, replay, resolve
from code_api.studio.ai_schemas import CreateProposalIn, DraftAnswer
from code_api.studio.models import Draft, DraftProposal, DraftScore, Revision
from code_schema import Node, NodeFiles, Resource
from code_schema.edits import Accepted, AddFigure, Edit, SetFigure
from code_schema.provenance import Receipt, Source, digest
from code_schema.refs import FigureRef, ResourceRef
from code_schema.writer import node_texts

SITES = {"block": "page-drafting", "resource": "resource-suggestion", "figure": "figure-data"}
PROMPTS = {"block": "draft-block@1", "resource": "suggest-resource@1", "figure": "draft-figure@1"}
EVALUATION_PROMPT = "block-evaluation@1"
# What a proposal for a figure not yet made is asked for: its stem is free only once it is made.
NEW_FIGURE = str(FigureRef("new"))


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def validate(draft: Draft, base: Revision, node: Node) -> Node:
    files = NodeFiles(node_texts(node), drafts.images_of(base))
    again, findings = drafts.read(draft.node_id, draft.folder, files)
    if again is None or again != node:
        raise InvalidEdit(
            "The proposed content does not validate or round-trip.", problems=findings
        )
    return again


def enqueue(identity: str) -> None:
    from code_api.studio.tasks import draft_with_ai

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


def _sources(body: CreateProposalIn) -> list[dict[str, Any]]:
    sources = [s.model_dump() for s in body.sources]
    if len({s["id"] for s in sources}) != len(sources):
        raise BadSource("Each source needs its own id.")
    for source in sources:
        url = urlsplit(source["url"])
        if source["url"] and (
            url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password
        ):
            raise BadSource("A source link must be an HTTP(S) URL without credentials.")
        if any(
            (url.hostname or "") == domain or (url.hostname or "").endswith("." + domain)
            for domain in ("khanacademy.org", "khanacademy.com")
        ):
            raise BadSource("Khan Academy can be linked, but its material is not sent to a model.")
    return sources


def _candidates(
    body: CreateProposalIn, node: Node, draft: Draft, base: Revision
) -> list[dict[str, Any]]:
    given = body.candidates
    if not given:
        taken = {r.url for r in node.resources}
        offered = {
            resource.url: (indexed.id, at, resource)
            for indexed in live.current().nodes.values()
            for at, resource in enumerate(indexed.resources)
            if resource.url not in taken
        }
        given = [
            {"id": f"indexed-{node_id}-{at}", **as_json(resource)}
            for node_id, at, resource in list(offered.values())[:30]
        ]
    captured = []
    for at, entry in enumerate(given):
        identity = str(entry.get("id", f"candidate-{at}"))
        resource = as_json(checked(Resource, {k: v for k, v in entry.items() if k != "id"}))
        url = urlsplit(resource["url"])
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise BadSource("A candidate needs an HTTP(S) URL without credentials.")
        validate(draft, base, add_candidate(node, resource).run(node))
        captured.append({"id": identity, **resource})
    if not captured or len({c["id"] for c in captured}) != len(captured):
        raise BadSource("Supply distinct resource candidates, or index resources first.")
    return captured


def create(draft: Draft, body: CreateProposalIn, *, by: User) -> DraftProposal:
    active(by, Role.AUTHOR, "use AI drafting")
    existing = DraftProposal.objects.filter(draft=draft, request_id=body.request_id).first()
    if existing is not None:
        if (
            existing.requested_by_id != by.pk
            or existing.kind != body.kind
            or existing.target != body.target
            or existing.context.get("request_hash") != digest(body.model_dump(mode="json"))
        ):
            raise ProposalClosed("This request id already names a different proposal.")
        return existing
    route = route_for(SITES[body.kind])
    if isinstance(route, Refused):
        raise ModelRefused(route.code, route.sentence)
    with transaction.atomic():
        locked = Draft.objects.select_for_update().get(pk=draft.pk)
        drafts.need(locked, Draft.State.OPEN)
        duplicate = DraftProposal.objects.filter(draft=locked, request_id=body.request_id).first()
        if duplicate is not None:
            return create(locked, body, by=by)
        base = drafts.latest(locked)
        if base.number != body.based_on:
            raise drafts.Stale(base)
        node = drafts.readable(locked, base)
        sources = _sources(body)
        candidates = _candidates(body, node, locked, base) if body.kind == "resource" else []
        if body.kind == "resource":
            if body.target != "resources":
                raise WrongTarget("Resource suggestions belong to Resources.")
            current: dict[str, Any] = {}
        elif body.kind == "figure":
            if not isinstance(target_of(body.target), FigureRef):
                raise WrongTarget("Choose a figure target.")
            if body.target != NEW_FIGURE:
                payload(node, body.target)
            if body.copy_text is None or body.copy_digest != text_digest(body.copy_text):
                raise CopyChanged("The figure working copy changed before asking.")
            try:
                current = yaml.safe_load(body.copy_text)
            except yaml.YAMLError:
                raise InvalidEdit("The figure working copy is not valid YAML.") from None
            if not isinstance(current, dict) or "component" not in current:
                raise WrongTarget("Choose a figure component first.")
        else:
            if isinstance(target_of(body.target), FigureRef):
                raise WrongTarget("Use the figure composer's Ask.")
            current = payload(node, body.target)
        prompt_id = PROMPTS[body.kind]
        messages = build_messages(
            prompt_id, node, body.target, body.instruction, sources, candidates, current
        )
        proposal = DraftProposal.objects.create(
            job=lifecycle.start("ai-drafting", by=by),
            draft=locked,
            base_revision=base,
            requested_by=by,
            request_id=body.request_id,
            kind=body.kind,
            target=body.target,
            instruction=body.instruction,
            prompt_id=prompt_id,
            sources=sources,
            candidates=candidates,
            copy_digest=body.copy_digest,
            context={
                "current": current,
                "messages": messages,
                "request_hash": digest(body.model_dump(mode="json")),
                "figure_at": body.figure_at,
                "figure_question": body.figure_question,
            },
        )
        transaction.on_commit(lambda: _send(str(proposal.public_id)))
    return proposal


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
        timeout = route.timeout or gateway.DEFAULT_TIMEOUT
        runs = timedelta(seconds=timeout * (2 * rounds + 2) + 60)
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


def public_receipt(proposal: DraftProposal) -> Receipt:
    assert proposal.call is not None
    sources = []
    for source in proposal.sources:
        reference = {"hash": digest(source)}
        if source.get("public"):
            reference.update({k: source[k] for k in ("title", "url", "licence") if source.get(k)})
        sources.append(reference)
    if proposal.kind == "resource" and proposal.raw is not None:
        selected = proposal.raw["value"].get("candidate_id")
        for candidate in proposal.candidates:
            if candidate["id"] == selected:
                sources.append({"hash": digest(candidate)})
    return Receipt(
        proposal.call.model,
        proposal.prompt_id,
        dict(proposal.call.call_settings),
        tuple(Source(**source) for source in sources),
    )


@model_values()
def chosen(proposal: DraftProposal, resolutions: dict[str, Any]) -> dict[str, Any]:
    if proposal.state != "ready" or proposal.call is None:
        raise ProposalClosed("This proposal is not ready to apply.")
    try:
        value = resolve(Replay(proposal.candidate, proposal.conflicts), resolutions)
    except ValueError as error:
        raise Unresolved(str(error)) from None
    if not isinstance(value, dict):
        raise InvalidEdit("The resolved edit must have the selected item's shape.")
    return value


def accept(
    proposal: DraftProposal, *, by: User, based_on: int, resolutions: dict[str, Any]
) -> Revision:
    active(by, Role.AUTHOR, "use AI drafting")
    with transaction.atomic():
        draft = Draft.objects.select_for_update().get(pk=proposal.draft_id)
        held = DraftProposal.objects.select_for_update().get(pk=proposal.pk)
        if held.state == "accepted":
            return drafts.latest(draft)
        drafts.need(draft, Draft.State.OPEN)
        current = drafts.latest(draft)
        if current.number != based_on or current.pk != held.base_revision_id:
            raise drafts.Stale(current)
        if held.kind == "figure":
            raise ProposalClosed("Use the composer and Save to the page to apply figure data.")
        value = chosen(held, resolutions)
        node = drafts.readable(draft, current)
        # A resource is added at the list's end: its receipt goes to the place it takes.
        bound = (
            ResourceRef(len(node.resources)) if held.kind == "resource" else target_of(held.target)
        )
        score_target = str(bound)
        accepted = Accepted(
            edit=_candidate_edit(held, node, value),
            identity=str(held.public_id),
            receipt=public_receipt(held),
            ref=bound,
        )
        saved = drafts.save(draft, based_on=based_on, edit=accepted, by=by)
        held.outcome, held.accepted_revision, held.applied_by = "accepted", saved.revision, by
        held.save(update_fields=["outcome", "accepted_revision", "applied_by"])
        final = next(
            (attempt for attempt in reversed(held.evaluations) if attempt.get("score")), None
        )
        if final is not None:
            score_value = final["score_value"]
            if held.kind == "resource":
                selected = next(
                    (item for item in held.candidates if item["id"] == value.get("candidate_id")),
                    None,
                )
                score_matches = selected is not None and digest(
                    {key: field for key, field in selected.items() if key != "id"}
                ) == digest(score_value)
            else:
                score_matches = digest(value) == digest(score_value)
            if score_matches:
                _save_score(held, saved.revision, score_target)
        return saved.revision


def discard(proposal: DraftProposal) -> None:
    with transaction.atomic():
        held = DraftProposal.objects.select_for_update().get(pk=proposal.pk)
        if held.outcome == "accepted":
            raise ProposalClosed("An applied proposal is part of the draft's history.")
        held.outcome = "discarded"
        held.save(update_fields=["outcome"])
        # A run still going is stopped: its answer, if one comes, is kept as evidence only.
        lifecycle.cancel(held.job)


def _accepted_figure(
    draft: Draft,
    held: DraftProposal | None,
    *,
    based_on: int,
    edit: AddFigure | SetFigure,
    association: dict[str, Any],
) -> tuple[DraftProposal, Accepted, dict[str, Any]]:
    """The figure proposal `association` names, checked against this save: its target, its base
    revision, the working copy it was asked from and, for a new figure, its placement."""
    target = str(FigureRef(edit.stem)) if isinstance(edit, SetFigure) else NEW_FIGURE
    at, question = (None, None) if isinstance(edit, SetFigure) else (edit.at, edit.question)
    if held is None or held.kind != "figure" or held.target != target:
        raise ProposalClosed("This figure proposal belongs to another target.")
    if drafts.latest(draft).pk != held.base_revision_id or based_on != held.base_revision.number:
        raise drafts.Stale(drafts.latest(draft))
    if association.get("copy_digest") != held.copy_digest:
        raise CopyChanged("The figure working copy changed before Use.")
    if target == NEW_FIGURE and (
        held.context.get("figure_at") != at or held.context.get("figure_question") != question
    ):
        raise ProposalClosed("The new figure's placement changed.")
    value = chosen(held, association.get("resolutions", {}))
    figure_text(value, held.context["current"]["component"])
    accepted = Accepted(
        edit=edit,
        identity=str(held.public_id),
        receipt=public_receipt(held),
        ref=FigureRef(edit.stem) if isinstance(edit, SetFigure) else None,
        component=held.context["current"]["component"],
    )
    return held, accepted, value


def _proposal(draft: Draft, association: dict[str, Any], *, lock: bool) -> DraftProposal | None:
    rows = DraftProposal.objects.select_for_update() if lock else DraftProposal.objects
    return rows.filter(public_id=str(association.get("proposal_id", "")), draft=draft).first()


def check_figure(
    draft: Draft,
    *,
    based_on: int,
    by: User,
    edit: AddFigure | SetFigure,
    association: dict[str, Any],
) -> drafts.Checked:
    """A figure kept with its proposal, checked as its save would be; the proposal is not consumed
    (part 8 spec, K5)."""
    active(by, Role.AUTHOR, "use AI drafting")
    held = _proposal(draft, association, lock=False)
    _, accepted, _ = _accepted_figure(
        draft, held, based_on=based_on, edit=edit, association=association
    )
    return drafts.check(draft, based_on=based_on, edit=accepted)


def save_figure(
    draft: Draft,
    *,
    based_on: int,
    by: User,
    edit: AddFigure | SetFigure,
    association: dict[str, Any],
) -> drafts.Saved:
    """Consume a figure receipt in the same transaction as the ordinary file save."""
    active(by, Role.AUTHOR, "use AI drafting")
    with transaction.atomic():
        locked = Draft.objects.select_for_update().get(pk=draft.pk)
        held, accepted, value = _accepted_figure(
            locked,
            _proposal(locked, association, lock=True),
            based_on=based_on,
            edit=edit,
            association=association,
        )
        before = drafts.readable(locked, drafts.latest(locked))
        saved = drafts.save(locked, based_on=based_on, by=by, edit=accepted)
        score_target = str(accepted.bound(before, drafts.readable(locked, saved.revision)))
        held.outcome, held.accepted_revision, held.applied_by = "accepted", saved.revision, by
        held.save(update_fields=["outcome", "accepted_revision", "applied_by"])
        final = next(
            (attempt for attempt in reversed(held.evaluations) if attempt.get("score")), None
        )
        if final is not None and digest(value) == digest(final["score_value"]):
            _save_score(held, saved.revision, score_target)
        return saved
