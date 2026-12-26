"""Review locks text, publication locks the bundle, and catalogue reads recheck the graph."""

import json
import re
from importlib.resources import files
from typing import Any

from django.db import transaction
from django.utils import timezone

from code_api.accounts.services import Judging, Role, User, active, judging
from code_api.ai import services as ai
from code_api.ai import services as gateway
from code_api.ai.services import Refused
from code_api.content.schemas import RouteOut
from code_api.errors import RequestError
from code_api.jobs import services as lifecycle
from code_api.jobs.services import Job
from code_api.tracks import _connecting as connecting
from code_api.tracks._writing import _restored, _reviewed
from code_api.tracks.models import ConnectingText, NamedTrack, RouteBundle

DECIDE = "decide connecting text"


def writer(item: ConnectingText) -> int | None:
    """The account whose edit wrote the current text; None for model text."""
    if item.origin != "person":
        return None
    edit = item.events.filter(action="edit").order_by("-version").first()
    return None if edit is None else edit.actor_id


def flags(text: str, context: dict[str, Any]) -> list[str]:
    findings = []
    if "http" in text.lower():
        findings.append("Contains an external link")
    numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", text))
    if numbers - set(re.findall(r"\b\d+(?:\.\d+)?\b", json.dumps(context))):
        findings.append("Contains numbers absent from the permitted claims")
    if len(text.split()) < 5:
        findings.append("Very short connecting text")
    return findings


@transaction.atomic
def review(
    bundle: RouteBundle,
    key: str,
    action: str,
    *,
    expected: int,
    by: User,
    text: str = "",
    note: str = "",
) -> ConnectingText:
    """A reviewer's edit or approval of one of the bundle's texts, by its key; the bundle is locked
    by the caller (`held`)."""
    user = active(by, Role.REVIEWER, DECIDE)
    if not connecting.current(bundle):
        raise RequestError("This route changed; generate a fresh bundle before reviewing.")
    if bundle.state in {"queued", "running"}:
        raise RequestError("Wait for generation before editing or approving.")
    item = bundle.connecting_texts.select_for_update().filter(key=key).first()
    if item is None or item.version != expected:
        raise RequestError("This text changed; reload before reviewing.")
    if len(note) > 4000:
        raise RequestError("Keep the note within 4,000 characters.")
    if action == "edit":
        text = text.strip()
        if not text or len(text) > 1000:
            raise RequestError("Connecting text needs 1–1,000 characters.")
        changes = {
            "text": text,
            "state": "ready",
            "origin": "person",
            "flags": flags(text, item.context),
        }
    elif action == "approve":
        if item.state not in {"ready", "approved"} or not item.text:
            raise RequestError("Write or generate text before approving.")
        # Nobody approves what they wrote; an operator may, with a reason, logged (invariant 5).
        said = judging(user, wrote=writer(item) == user.pk)
        if said is Judging.WROTE_IT:
            raise RequestError("You wrote this text; another reviewer must approve it.")
        if said.needs_reason:
            if not note.strip():
                raise RequestError("Approving your own text needs a reason.")
            action = "self-approve"
        found = flags(item.text, item.context)
        if found and not note.strip():
            raise RequestError("Approving flagged text needs a note.")
        changes = {"state": "approved", "flags": found}
    else:
        raise RequestError("Unknown review action.")
    _reviewed(item, action, changes, by=user, note=note.strip())
    # A refused model does not prevent a reviewer from writing every item by hand.
    if bundle.state != "ready":
        bundle.by_hand = True
        bundle.save(update_fields=["by_hand"])
    return item


def rewrite(bundle: RouteBundle, key: str, *, expected: int, by: User, note: str) -> ConnectingText:
    """One text written again by the model, at a reviewer's note. It locks the bundle itself, in a
    short transaction of its own: the model is asked with no lock held, then the answer kept."""
    user = active(by, Role.REVIEWER, DECIDE)
    with transaction.atomic():
        bundle = RouteBundle.objects.select_for_update().get(pk=bundle.pk)
        item = bundle.connecting_texts.select_for_update().filter(key=key).first()
        if (
            item is None
            or not connecting.current(bundle)
            or item.version != expected
            or bundle.state in {"queued", "running"}
        ):
            raise RequestError("This route or text changed; reload first.")
        _reviewed(item, "rewrite", {"state": "rewriting"}, by=user, note=note)
        reserved = item.version
    # The rewrite is one model run, answered inside the reviewer's request (part 9 spec, J5).
    job = lifecycle.start("connecting-rewrite", by=user)
    ai.claim(job)
    try:
        prompt = files("code_api.ai.prompts").joinpath("connecting-text.v1.txt").read_text()
        result = gateway.call(
            "connecting-text",
            [
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": json.dumps({"items": [item.context], "reviewer_note": note}),
                },
            ],
            by=user,
            prompt_id="connecting-text@1",
            reply=connecting.BundleReply,
            job=job,
        )
        with transaction.atomic():
            RouteBundle.objects.select_for_update().get(pk=bundle.pk)
            item.refresh_from_db()
            if item.version != reserved:
                raise RequestError("A newer edit replaced this rewrite.")
            failed = (
                isinstance(result, Refused)
                or not isinstance(result.value, connecting.BundleReply)
                or len(result.value.texts) != 1
                or result.value.texts[0].key != key
            )
            if failed:
                back = "ready" if item.text else "pending"
                _restored(item, {"state": back})
            else:
                assert not isinstance(result, Refused) and isinstance(
                    result.value, connecting.BundleReply
                )
                answer = result.value.texts[0].text.strip()
                changes = {
                    "text": answer,
                    "state": "ready",
                    "origin": "model",
                    "flags": flags(answer, item.context),
                }
                _reviewed(item, "rewritten", changes, by=user, note=note)
    except BaseException:
        lifecycle.finish_if_running(job, Job.State.FAILED, "CA0602")
        raise
    ending = Job.State.REFUSED if failed else Job.State.SUCCEEDED
    lifecycle.finish_if_running(job, ending, "CA0602" if failed else "")
    if failed:
        raise RequestError("The rewrite was unavailable; the previous text is preserved.")
    return item


def eligible(bundle: RouteBundle, route: RouteOut | None) -> bool:
    """Whether the bundle may be a named track; `route` is its route as woven now."""
    items = list(bundle.connecting_texts.all())
    expected = {item["key"] for item in connecting.contexts(bundle.snapshot)}
    return (
        bundle.state == "ready"
        and connecting.matches(bundle, route)
        and {item.key for item in items} == expected
        and all(item.state == "approved" and item.text for item in items)
    )


@transaction.atomic
def publish(bundle: RouteBundle, name: str, *, by: User) -> NamedTrack:
    """The bundle as a named track, once every text on its current route is approved; the bundle
    is locked by the caller (`held`)."""
    user = active(by, Role.REVIEWER, DECIDE)
    if not eligible(bundle, *connecting.woven([bundle])):
        raise RequestError("Review every text on a current full route before publishing.")
    name = name.strip()
    if not name or len(name) > 120:
        raise RequestError("A track name needs 1–120 characters.")
    target_key = connecting.digest({"goals": sorted(bundle.snapshot["goals"])})
    track, _ = NamedTrack.objects.update_or_create(
        target_key=target_key,
        defaults={
            "name": name,
            "bundle": bundle,
            "published_by": user,
            "published_at": timezone.now(),
        },
    )
    return track
