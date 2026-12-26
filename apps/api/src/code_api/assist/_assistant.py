"""Private, draft-scoped author conversations that can only queue normal block proposals."""

import json
from dataclasses import dataclass
from importlib.resources import files
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from code_api.accounts.services import Role, User, active
from code_api.ai import services as ai
from code_api.ai import services as gateway
from code_api.ai.services import Refused
from code_api.assist._asking import Ask, ask
from code_api.assist._edits import payload
from code_api.assist._refusals import DraftingError
from code_api.assist.models import AssistantAction, AssistantSession, AssistantTurn
from code_api.assist.schemas import AssistantReply
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_api.errors import DomainError
from code_api.jobs import services as lifecycle
from code_api.jobs.services import Job
from code_schema import BlockRef, Node

PROMPT_ID = "author-assistant@1"
MAX_TURNS = 20
RECENT_TURNS = 11
MAX_BLOCKS = 40


class NoSuchSession(DomainError):
    code, status = "CA0201", 404
    says = "No assistant session has that id."


class CannotTurn(DomainError):
    """The conversation takes no such message now."""

    code = "CA0410"


class BadMessage(CannotTurn):
    status = 422


def _context(node: Node, revision: int) -> tuple[dict[str, Any], dict[str, str]]:
    blocks: list[dict[str, str]] = []
    allowed: dict[str, str] = {}
    for at in range(min(len(node.blocks), MAX_BLOCKS)):
        target = str(BlockRef(at))
        try:
            current = payload(node, target)
        except DraftingError:
            continue
        kind = str(current.get("kind", "block"))
        summary = json.dumps(current, ensure_ascii=False, sort_keys=True)[:600]
        blocks.append({"target": target, "kind": kind, "content": summary})
        allowed[target] = kind
    return (
        {
            "draft_revision": revision,
            "node": {"id": node.id, "title": node.title, "claim": node.claim, "level": node.level},
            "blocks": blocks,
        },
        allowed,
    )


def _messages(
    session: AssistantSession,
    current_text: str,
    context: dict[str, Any],
) -> list[dict[str, str]]:
    system = (
        files("code_api.ai.prompts").joinpath("author-assistant.v1.txt").read_text(encoding="utf-8")
    )
    messages = [{"role": "system", "content": system}]
    # Only turns that were answered: a running or dead one has no reply to replay.
    prior = list(session.turns.exclude(answer="").order_by("-number")[:RECENT_TURNS])
    for turn in reversed(prior):
        messages.append({"role": "user", "content": turn.user_text})
        assistant_text = turn.answer
        action_text = list(turn.actions.order_by("number").values_list("target", "instruction"))
        if action_text:
            assistant_text += "\nProposed actions: " + "; ".join(
                f"{target}: {instruction}" for target, instruction in action_text
            )
        messages.append({"role": "assistant", "content": assistant_text})
    messages.append(
        {
            "role": "user",
            "content": json.dumps(
                {"draft_context": context, "request": current_text}, ensure_ascii=False
            ),
        }
    )
    return messages


@dataclass(frozen=True)
class Listed:
    """A conversation in its owner's list, with how many turns it holds."""

    session: AssistantSession
    turns: int


def list_sessions(*, by: User) -> list[Listed]:
    """Its owner's latest 30 conversations, their turns counted in the one query."""
    found = (
        AssistantSession.objects.filter(owner=by)
        .select_related("draft")
        .annotate(turn_count=Count("turns"))
        .order_by("-updated_at", "-pk")[:30]
    )
    return [Listed(session, session.turn_count) for session in found]


def session_of(identity: UUID, *, by: User) -> AssistantSession:
    """The conversation a route names, if `by` owns it: nobody else's is found."""
    session = (
        AssistantSession.objects.filter(public_id=identity, owner=by)
        .select_related("draft")
        .first()
    )
    if session is None:
        raise NoSuchSession()
    return session


def create_session(draft: Draft, *, by: User) -> AssistantSession:
    active(by, Role.AUTHOR, "use the assistant")
    drafts.need(draft, Draft.State.OPEN)
    drafts.readable(draft)
    return AssistantSession.objects.create(draft=draft, owner=by)


def _reserve_turn(
    session: AssistantSession, request_id: UUID, text: str, *, by: User
) -> tuple[AssistantSession, AssistantTurn, dict[str, Any], dict[str, str], bool]:
    with transaction.atomic():
        session = (
            AssistantSession.objects.select_for_update(of=("self",))
            .select_related("draft")
            .get(pk=session.pk, owner=by)
        )
        existing = AssistantTurn.objects.filter(session=session, request_id=request_id).first()
        if existing is not None:
            if existing.user_text != text:
                raise CannotTurn("That request id already names another message.")
            revision = drafts.latest(session.draft)
            node = drafts.readable(session.draft, revision)
            context, allowed = _context(node, revision.number)
            return session, existing, context, allowed, False
        drafts.need(session.draft, Draft.State.OPEN)
        if session.turns.filter(lifecycle.going("job")).exists():
            raise CannotTurn("Wait for the current assistant turn to finish.")
        number = session.turns.count() + 1
        if number > MAX_TURNS:
            raise CannotTurn("This conversation reached its 20-turn limit.")
        revision = drafts.latest(session.draft)
        node = drafts.readable(session.draft, revision)
        context, allowed = _context(node, revision.number)
        # Answered inside this request: claimed now, finished before it returns.
        job = lifecycle.start("assistant-turn", by=by)
        ai.claim(job)
        turn = AssistantTurn.objects.create(
            session=session, number=number, request_id=request_id, user_text=text, job=job
        )
        session.updated_at = timezone.now()
        session.save(update_fields=["updated_at"])
        return session, turn, context, allowed, True


def _safe_refusal(refusal: Refused) -> str:
    return f"I couldn't answer this turn ({refusal.code}). No proposals were created."


def send_turn(
    session: AssistantSession, request_id: UUID, text: str, *, by: User
) -> AssistantSession:
    """One message in a conversation `by` owns (`session_of`), answered inside the request. The
    turn is reserved in a short transaction of its own, so the model is asked with no lock held."""
    active(by, Role.AUTHOR, "use the assistant")
    normalized = text.strip()
    if not normalized:
        raise BadMessage("Write a message first.")
    if len(normalized) > 4000:
        raise BadMessage("A message can be at most 4,000 characters.")
    session, turn, context, allowed, is_new = _reserve_turn(session, request_id, normalized, by=by)
    if not is_new:
        return session
    try:
        result = gateway.call(
            "assistant",
            _messages(session, normalized, context),
            by=by,
            prompt_id=PROMPT_ID,
            reply=AssistantReply,
            draft=session.draft.public_id,
            job=turn.job,
        )
    except BaseException:
        # The turn is not left running: it failed, and the error goes on (Review Focus 4).
        lifecycle.finish_if_running(turn.job, Job.State.FAILED, "CA0410")
        raise
    if isinstance(result, Refused) or not isinstance(result.value, AssistantReply):
        refusal = (
            result
            if isinstance(result, Refused)
            else Refused("CA0406", "The reply was not in the shape asked for.")
        )
        with transaction.atomic():
            # A turn past its deadline reads failed: it keeps no answer (#583).
            if lifecycle.finish_if_running(turn.job, Job.State.REFUSED, refusal.code):
                turn.answer = _safe_refusal(refusal)
                turn.save(update_fields=["answer"])
        return session

    accepted: list[tuple[str, str]] = []
    used_targets: set[str] = set()
    for suggested in result.value.actions:
        if suggested.target not in allowed or suggested.target in used_targets:
            continue
        instruction = suggested.instruction.strip()
        if not instruction:
            continue
        used_targets.add(suggested.target)
        accepted.append((suggested.target, instruction))
    with transaction.atomic():
        if not lifecycle.finish_if_running(turn.job, Job.State.SUCCEEDED):
            return session  # past its deadline: no answer, no proposals (#583)
        turn.answer = result.value.answer.strip()
        turn.save(update_fields=["answer"])
        for number, (target, instruction) in enumerate(accepted, start=1):
            AssistantAction.objects.create(
                turn=turn, number=number, target=target, instruction=instruction
            )
        session.updated_at = timezone.now()
        session.save(update_fields=["updated_at"])

    for stored_action in turn.actions.all():
        try:
            proposal = ask(
                session.draft,
                Ask(
                    request_id=stored_action.request_id,
                    based_on=context["draft_revision"],
                    kind="block",
                    target=stored_action.target,
                    instruction=stored_action.instruction,
                ),
                by=by,
            )
        except DomainError as error:
            stored_action.code, stored_action.detail = error.code, error.detail
            stored_action.save(update_fields=["code", "detail"])
        else:
            stored_action.proposal = proposal
            stored_action.save(update_fields=["proposal"])
    session.refresh_from_db()
    return session
