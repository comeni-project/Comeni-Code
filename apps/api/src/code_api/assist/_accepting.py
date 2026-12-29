"""Accepting or discarding a proposal: a normal transactional save, its receipt kept; a
proposal's outcome is written only here (part 10 spec, A4)."""

from typing import Any

from django.db import transaction

from code_api.accounts.services import Role, User, active
from code_api.assist._edits import (
    figure_text,
    target_of,
)
from code_api.assist._refusals import (
    CopyChanged,
    InvalidEdit,
    ProposalClosed,
    Unresolved,
    model_values,
)
from code_api.assist._replay import Replay, resolve
from code_api.assist._running import _candidate_edit, _save_score
from code_api.assist._sites import NEW_FIGURE
from code_api.assist.models import DraftProposal
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, Revision
from code_api.jobs import services as lifecycle
from code_schema.edits import Accepted, AddFigure, SetFigure
from code_schema.provenance import Receipt, Source, digest
from code_schema.refs import FigureRef, ResourceRef


def _accepted(held: DraftProposal, revision: Revision, by: User) -> None:
    """A proposal kept: the one writer of an accepted outcome (part 10 spec, A4)."""
    held.outcome, held.accepted_revision, held.applied_by = (
        DraftProposal.Outcome.ACCEPTED,
        revision,
        by,
    )
    held.save(update_fields=["outcome", "accepted_revision", "applied_by"])


def _discarded(held: DraftProposal) -> None:
    """A proposal let go: the one writer of a discarded outcome."""
    held.outcome = DraftProposal.Outcome.DISCARDED
    held.save(update_fields=["outcome"])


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
        draft = drafts.lock(proposal.draft)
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
        _accepted(held, saved.revision, by)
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
        if held.outcome == DraftProposal.Outcome.ACCEPTED:
            raise ProposalClosed("An applied proposal is part of the draft's history.")
        _discarded(held)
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
    current = drafts.latest(draft)
    if current.pk != held.base_revision_id or based_on != held.base_revision.number:
        raise drafts.Stale(current)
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


def _named(association: dict[str, Any]) -> str:
    return str(association.get("proposal_id", ""))


def _proposal(draft: Draft, association: dict[str, Any]) -> DraftProposal | None:
    """The draft's proposal an edit names, read."""
    return DraftProposal.objects.filter(public_id=_named(association), draft=draft).first()


def _held_proposal(draft: Draft, association: dict[str, Any]) -> DraftProposal | None:
    """The draft's proposal an edit names, locked for accepting it."""
    rows = DraftProposal.objects.select_for_update()
    return rows.filter(public_id=_named(association), draft=draft).first()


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
    held = _proposal(draft, association)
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
        locked = drafts.lock(draft)
        held, accepted, value = _accepted_figure(
            locked,
            _held_proposal(locked, association),
            based_on=based_on,
            edit=edit,
            association=association,
        )
        before = drafts.readable(locked, drafts.latest(locked))
        saved = drafts.save(locked, based_on=based_on, by=by, edit=accepted)
        score_target = str(accepted.bound(before, drafts.readable(locked, saved.revision)))
        _accepted(held, saved.revision, by)
        final = next(
            (attempt for attempt in reversed(held.evaluations) if attempt.get("score")), None
        )
        if final is not None and digest(value) == digest(final["score_value"]):
            _save_score(held, saved.revision, score_target)
        return saved
