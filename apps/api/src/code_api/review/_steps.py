"""Review (M4.5 spec, M4R.3–M4R.4; M4.9a spec, M4V.2): submit, withdraw, approve and send back,
the reviewer's answers to the node's questions and their verdicts per key.

Every transition locks the draft row, checks the state it needs, changes it and writes its event
in one transaction (M4R.5), so two people acting at once run one after the other and the second
finds the state moved.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from django.db import transaction
from django.utils import timezone

from code_api.accounts.services import Judging, Role, RoleTooLow, User, judging
from code_api.assist import services as assist
from code_api.content import services as live
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, DraftEvent, Revision
from code_api.errors import DomainError, sentence
from code_api.landing import services as landing
from code_api.landing.services import AlreadyLanding
from code_api.review._keys import Key, align, review_keys, same
from code_api.review._reading import Reading
from code_api.review.models import Review, Verdict
from code_schema import ExamQuestion, FigureFile, TryQuestion, Varied
from code_schema.answers import NotAnAnswer
from code_schema.exam import draw

State = Draft.State
Kind = DraftEvent.Kind


class ChecklistFails(DomainError):
    code, status = "CA0212", 422
    says = "The checklist does not pass."

    def __init__(self, items: list[drafts.Item]) -> None:
        super().__init__()
        self.items = [item.out for item in items]


class Contributor(DomainError):
    """Nobody approves or rejects a draft they contributed to, unless an operator (M4R.2)."""

    code, status = "CA0213", 403
    says = "You saved this draft: a reviewer who did not, or an operator, decides it."


class NeedsReason(DomainError):
    """A send back from approved and a self-approval each need a reason."""

    code, status = "CA0214", 422
    says = "Say why, in a sentence."


class NotSubmittedRevision(DomainError):
    code = "CA0216"

    def __init__(self, submitted: int) -> None:
        super().__init__(
            f"Revision {submitted} is the one submitted; reload the draft and review it."
        )
        self.submitted = submitted


class NoSuchQuestion(DomainError):
    code, status = "CA0217", 404
    says = "The submitted revision asks no question with this id."


class WrongAnswerKind(DomainError):
    """What was given cannot answer the question."""

    code, status = "CA0218", 422


class NothingToSendBack(DomainError):
    """A send back from review with no `changes` verdict and no note."""

    code, status = "CA0223", 422
    says = "Request a change on a block, or say why, to send it back."


class Keyed(DomainError):
    """A refusal naming review keys, after what it says."""

    status = 422

    def __init__(self, keys: list[str]) -> None:
        super().__init__(f"{self.says}: {', '.join(keys)}.")
        self.keys = keys


class NoSuchKey(Keyed):
    code, status = "CA0219", 404
    says = "The submitted revision does not have"


class NotAnswered(Keyed):
    code = "CA0220"
    says = "Answer each question before approving it"


class NeedsNote(Keyed):
    code = "CA0221"
    says = "Say what to change"


class NotApproved(Keyed):
    """Keys this reviewer has not approved, at approval."""

    code = "CA0222"
    says = "Approve every block first; not approved"


class NeedsScoreAgreement(Keyed):
    code = "CA0227"
    says = "Say whether you agree with the score"


def _locked(draft: Draft) -> Draft:
    return drafts.lock(draft)


def _reason(reason: str) -> str:
    if not reason.strip():
        raise NeedsReason()
    return reason.strip()


def _judge(look: drafts.Look, by: User) -> bool:
    """Whether `by` may approve or reject, by the one rule (invariant 5): True when it is an
    operator judging their own draft (self-approval); refused in review's words otherwise."""
    said = judging(by, wrote=by in look.contributors)
    if said is Judging.TOO_LOW:
        raise RoleTooLow()
    if said is Judging.WROTE_IT:
        raise Contributor()
    return said.needs_reason


def _submitted(look: drafts.Look, revision: int) -> Revision:
    """The submitted revision, which the call must name (M4R.3)."""
    current = look.revision
    if current.number != revision:
        raise NotSubmittedRevision(current.number)
    return current


def _passes(look: drafts.Look) -> None:
    failed = [item for item in look.checklist if not item.passed]
    if failed:
        raise ChecklistFails(failed)


def submit(draft: Draft, *, revision: int, by: User) -> Draft:
    with drafts.moving(draft, "submit") as move:
        current = move.look.revision
        if current.number != revision:
            raise drafts.Stale(current)
        _passes(move.look)
        move.done(by=by)
    return move.draft


def withdraw(draft: Draft, *, by: User) -> Draft:
    with drafts.moving(draft, "withdraw") as move:
        drafts.need_contributor(move.draft, by)
        move.done(by=by)
    return move.draft


def send_back(draft: Draft, *, reason: str, by: User, revision: int | None = None) -> Draft:
    """Back to its author (M4.9a spec, M4V.2): from review, by whoever may approve, with this
    reviewer's requests or a note; from approved, by an operator, with a reason (M4R.3)."""
    with drafts.moving(draft, "send_back", "unapprove") as move:
        if move.name == "unapprove":
            _unapprove(move, reason=reason, by=by)
        else:
            _send_back(move, reason=reason, by=by, revision=revision)
    return move.draft


def _unapprove(move: drafts.Move, *, reason: str, by: User) -> None:
    """An operator takes back an approval, with a reason, while no landing holds the draft."""
    if not by.can_act_as(Role.OPERATOR):
        raise RoleTooLow()
    held = landing.live([move.draft]).get(move.draft.pk)
    if held is not None:
        raise AlreadyLanding(move.draft, held)
    move.done(by=by, reason=_reason(reason))


def _send_back(move: drafts.Move, *, reason: str, by: User, revision: int | None) -> None:
    """A judge sends a submission back with their requests or a note; it closes their review."""
    locked = move.draft
    _judge(move.look, by)
    current = _submitted(move.look, -1 if revision is None else revision)
    found = _review(locked, by)
    asks = [v for v in _verdicts(found).values() if v.verdict == Verdict.Given.CHANGES]
    why = reason.strip()
    if not asks and not why:
        raise NothingToSendBack()
    event = move.done(by=by, reason=why, revision=current.number)
    if found is not None:
        found.decision = event
        found.save(update_fields=["decision"])


@dataclass(frozen=True)
class SentBack:
    event: DraftEvent
    requests: list[Verdict]  # the `changes` verdicts, in the reading order of what was sent back
    # Each request's key in the draft's latest revision, or None when the author deleted its block
    # (M4.9b spec, M4RS.3).
    now: dict[str, str | None]


def sent_back(of: Sequence[Draft]) -> dict[int, SentBack]:
    """Each draft's last send back, while it has not been submitted again since (M4V.4), by the
    draft's key: a few queries for any number of drafts."""
    lasts = drafts.last_events(of, Kind.SUBMITTED, Kind.SENT_BACK)
    backs = {key: event for key, event in lasts.items() if event.kind == Kind.SENT_BACK}
    decided = {
        found.decision_id: found
        for found in Review.objects.filter(decision__in=backs.values()).prefetch_related("verdicts")
    }
    seen = drafts.looks([draft for draft in of if draft.pk in backs])
    return {
        draft.pk: _sent_back(look, backs[draft.pk], decided.get(backs[draft.pk].pk))
        for draft, look in seen.items()
    }


def _sent_back(look: drafts.Look, last: DraftEvent, decided: Review | None) -> SentBack:
    if decided is None:
        return SentBack(last, [], {})
    asks = sorted(
        (v for v in decided.verdicts.all() if v.verdict == Verdict.Given.CHANGES),
        key=lambda verdict: verdict.pk,
    )
    # Placed by the revision that was sent back, not the draft's latest, which the author may
    # have edited since; a revision that no longer reads keeps the order the requests were made.
    sent = None if last.revision is None else look.at(last.revision)
    node = None if sent is None else drafts.node_of(look.draft, sent)[0]
    if node is not None:
        shas = {} if sent is None else sent.images
        place = {key.key: at for at, key in enumerate(review_keys(node, shas))}
        asks.sort(key=lambda verdict: place.get(verdict.key, len(place)))
    latest = look.node
    if node is None or latest is None:
        now: dict[str, str | None] = {verdict.key: None for verdict in asks}
    else:
        sent_keys = review_keys(node, {} if sent is None else sent.images)
        latest_keys = review_keys(latest, look.revision.images)
        onward = {b: a for a, b in align(sent_keys, latest_keys).items() if b}
        now = {verdict.key: onward.get(verdict.key) for verdict in asks}
    return SentBack(last, asks, now)


# ── The review: the reviewer's answers to the submitted revision's questions (M4R.4) ───────────


@dataclass(frozen=True)
class Asked:
    id: str
    pool: Literal["try", "exam"]
    question: TryQuestion | ExamQuestion
    # A varied question is asked as its first drawing (M8.6 spec, V6): `question` is that, with
    # the figures it drew, and `varied` what it is drawn by.
    figures: tuple[FigureFile, ...] = ()
    varied: Varied | None = None


@dataclass(frozen=True)
class Answered:
    asked: Asked
    given: object | None  # None: not answered yet
    right: bool | None


def _readable(found: Reading) -> Reading:
    """The reading, refused when the draft's files no longer read."""
    if found.node is None:
        raise drafts.Unreadable(found.problems)
    return found


def _reading(draft: Draft) -> Reading:
    """The draft read once, refused when its files no longer read."""
    return _readable(Reading.of(draft))


def question_of(key: Key) -> Asked | None:
    if isinstance(key.content, TryQuestion):
        return Asked(key.content.id, "try", key.content)
    if isinstance(key.content, ExamQuestion):
        drawn, answer = draw(key.content, 0), key.content.answer
        varied = answer if isinstance(answer, Varied) else None
        return Asked(key.content.id, "exam", drawn.question, drawn.figures, varied)
    return None


def asked(draft: Draft) -> list[Asked]:
    """Every question the latest revision asks, in reading order: its try blocks, then its pool."""
    return [question for key in _reading(draft).keys if (question := question_of(key)) is not None]


def _reviewer(by: User) -> None:
    if not by.can_act_as(Role.REVIEWER):
        raise RoleTooLow()


def _submission(draft: Draft) -> DraftEvent:
    """The submission under review: the draft's latest `submitted` event. A review belongs to
    it, so a revision submitted again is reviewed afresh (#188)."""
    return drafts.last_events([draft], Kind.SUBMITTED)[draft.pk]


def _review(draft: Draft, by: User) -> Review | None:
    return Review.objects.filter(submission=_submission(draft), reviewer=by).first()


def _review_for(draft: Draft, by: User) -> Review:
    """`by`'s review of the submission, started if it has none."""
    found, _ = Review.objects.get_or_create(
        submission=_submission(draft),
        reviewer=by,
        defaults={"draft": draft, "number": drafts.latest(draft).number},
    )
    return found


def _verdicts(found: Review | None) -> dict[str, Verdict]:
    return {} if found is None else {verdict.key: verdict for verdict in found.verdicts.all()}


def _given(draft: Draft, by: User) -> dict[str, object]:
    found = _review(draft, by)
    return {} if found is None else dict(found.answers)


def _graded(question: Asked, given: object | None) -> Answered:
    if given is None:
        return Answered(question, None, None)
    return Answered(question, given, question.question.answer.is_right(given))


@dataclass(frozen=True)
class Reviewed:
    """One key of a review: its verdict and note, and a question's answer (M4V.4)."""

    key: Key
    verdict: str | None
    note: str
    answered: Answered | None  # None unless the key is a question
    change: str  # new, changed or same, against the live index (M4.9b spec, M4RS.2)
    before: Key | None = None  # what it was, when changed
    score: dict[str, Any] | None = None
    score_agreement: bool | None = None


@dataclass(frozen=True)
class Sheet:
    revision: int
    items: list[Reviewed]


def _sheet(reading: Reading, by: User, found: Review | None = None) -> Sheet:
    """Read under the caller's row lock, so a resubmission cannot land between the parts (#189);
    `found` is the reviewer's review when the caller has it."""
    draft, keys = reading.draft, reading.keys
    found = found if found is not None else _review(draft, by)
    given = {} if found is None else dict(found.answers)
    verdicts = _verdicts(found)
    landed = live.node(draft.node_id)
    earlier = [] if landed is None else review_keys(landed, live.image_shas(draft.node_id))
    by_key = {key.key: key for key in earlier}
    matched = align(earlier, keys)
    items = []
    for key in keys:
        question = question_of(key)
        verdict = verdicts.get(key.key)
        pair = matched[key.key]
        old = None if pair is None else by_key[pair]
        change = "new" if old is None else "same" if same(old, key) else "changed"
        items.append(
            Reviewed(
                key=key,
                verdict=None if verdict is None else verdict.verdict,
                note="" if verdict is None else verdict.note,
                answered=None if question is None else _graded(question, given.get(question.id)),
                change=change,
                before=old if change == "changed" else None,
                score=reading.scores.get(key.key),
                score_agreement=None if verdict is None else verdict.score_agreement,
            )
        )
    return Sheet(reading.revision.number, items)


def review_of(draft: Draft, *, by: User) -> Sheet:
    """`by`'s review of the submitted revision; a key is theirs to see only once answered."""
    _reviewer(by)
    with transaction.atomic():
        now = _locked(draft)  # its state now, not the caller's copy (#188)
        drafts.need(now, State.SUBMITTED)
        return _sheet(_reading(now), by)


def answer(draft: Draft, question_id: str, given: object, *, by: User) -> Answered:
    """Store or change one answer; what cannot answer the question is refused
    and stores nothing."""
    _reviewer(by)
    with transaction.atomic():
        locked = _locked(draft)
        drafts.need(locked, State.SUBMITTED)
        question = next((q for q in asked(locked) if q.id == question_id), None)
        if question is None:
            raise NoSuchQuestion()
        try:
            right = question.question.answer.is_right(given)
        except NotAnAnswer as wrong:
            raise WrongAnswerKind(sentence(wrong)) from wrong
        review = _review_for(locked, by)
        review.answers = {**review.answers, question_id: given}
        review.save(update_fields=["answers"])
    return Answered(question, given, right)


# ── The queue (M4.9b spec, M4RS.1) ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class QueuedKey:
    key: Key
    verdict: str | None
    answered: bool | None  # None unless the key is a question
    score: dict[str, Any] | None = None
    score_agreement: bool | None = None


@dataclass(frozen=True)
class Queued:
    draft: Draft
    contributors: list[User]
    title: str
    revision: int
    submitted_at: datetime
    reads: bool
    keys: list[QueuedKey]
    lowest_score: int | None


def queue(by: User) -> list[Queued]:
    """Every submitted draft `by` may judge, oldest submission first, with its keys and `by`'s
    verdicts (M4RS.1). No content: a draft's review is read when one of its blocks is opened."""
    _reviewer(by)
    submitted = list(drafts.in_state(State.SUBMITTED))
    seen = drafts.looks(submitted)
    judged = [d for d in submitted if judging(by, wrote=by in seen[d].contributors).allowed]
    submissions = drafts.last_events(judged, Kind.SUBMITTED)
    mine_by = {
        found.submission_id: found
        for found in Review.objects.filter(
            submission__in=submissions.values(), reviewer=by
        ).prefetch_related("verdicts")
    }
    scored = assist.scores(judged)
    found = []
    for draft in judged:
        submission = submissions[draft.pk]
        mine = mine_by.get(submission.pk)
        verdicts = _verdicts(mine)
        given = {} if mine is None else dict(mine.answers)
        reading = Reading(seen[draft], scored[draft.pk])
        node = reading.node
        found.append(
            Queued(
                draft=draft,
                contributors=seen[draft].contributors,
                title=draft.node_id if node is None else node.title,
                revision=reading.revision.number,
                submitted_at=submission.at,
                reads=node is not None,
                keys=[
                    QueuedKey(
                        key=key,
                        verdict=None if (v := verdicts.get(key.key)) is None else v.verdict,
                        answered=None if (q := question_of(key)) is None else q.id in given,
                        score=reading.scores.get(key.key),
                        score_agreement=(
                            None if (v := verdicts.get(key.key)) is None else v.score_agreement
                        ),
                    )
                    for key in reading.keys
                ],
                lowest_score=min(
                    (int(score["overall"]) for score in reading.scores.values()),
                    default=None,
                ),
            )
        )
    return sorted(
        found,
        key=lambda queued: (
            queued.lowest_score is None,
            6 if queued.lowest_score is None else queued.lowest_score,
            queued.submitted_at,
        ),
    )


# ── Verdicts (M4.9a spec, M4V.2) ────────────────────────────────────────────────────────────────


def _refuse(error: type[Keyed], keys: list[str]) -> None:
    if keys:
        raise error(keys)


@dataclass(frozen=True)
class Given:
    key: str
    verdict: Verdict.Given | None  # None clears it
    note: str = ""
    score_agreement: bool | None = None


def set_verdicts(draft: Draft, *, revision: int, verdicts: Sequence[Given], by: User) -> Sheet:
    """Set, change or clear verdicts on the submitted revision, all or nothing, in order."""
    with transaction.atomic():
        locked = _locked(draft)
        drafts.need(locked, State.SUBMITTED)
        look = drafts.Look(locked)
        _judge(look, by)
        _submitted(look, revision)
        reading = _readable(Reading(look))
        keys = {key.key: key for key in reading.keys}
        scores = reading.scores
        _refuse(NoSuchKey, [g.key for g in verdicts if g.key not in keys])
        # The reviewer's review, looked up once for the answers, the writes and the sheet.
        found = _review_for(locked, by)
        given = dict(found.answers)
        _refuse(
            NotAnswered,
            [
                g.key
                for g in verdicts
                if g.verdict == "approved"
                and (question := question_of(keys[g.key])) is not None
                and question.id not in given
            ],
        )
        _refuse(
            NeedsNote,
            [g.key for g in verdicts if g.verdict == "changes" and not g.note.strip()],
        )
        _refuse(
            NeedsScoreAgreement,
            [
                g.key
                for g in verdicts
                if g.verdict is not None and g.key in scores and g.score_agreement is None
            ],
        )
        # In order, so the same key twice keeps the last: then one delete and one upsert for all.
        last = {g.key: g for g in verdicts}
        cleared = [key for key, g in last.items() if g.verdict is None]
        if cleared:
            Verdict.objects.filter(review=found, key__in=cleared).delete()
        now = timezone.now()
        Verdict.objects.bulk_create(
            [
                Verdict(
                    review=found,
                    key=key,
                    kind=keys[key].kind,
                    verdict=g.verdict,
                    note=g.note.strip() if g.verdict == "changes" else "",
                    score_agreement=g.score_agreement if key in scores else None,
                    at=now,
                )
                for key, g in last.items()
                if g.verdict is not None
            ],
            update_conflicts=True,
            unique_fields=["review", "key"],
            update_fields=["kind", "verdict", "note", "score_agreement", "at"],
        )
        return _sheet(reading, by, found)


# ── Approve (M4R.2, M4R.3) ──────────────────────────────────────────────────────────────────────


def approve(draft: Draft, *, revision: int, reason: str, by: User) -> Draft:
    """Approve the submitted revision: a judge who approved every key (a question only once
    answered), the checklist still passing; an operator's own draft only with a reason, marked
    self-approved."""
    with drafts.moving(draft, "approve") as move:
        locked = move.draft
        own = _judge(move.look, by)
        current = _submitted(move.look, revision)
        why = _reason(reason) if own else reason.strip()
        _passes(move.look)
        keys = _readable(Reading(move.look)).keys
        found = _review(locked, by)
        verdicts = _verdicts(found)
        _refuse(
            NotApproved,
            [
                key.key
                for key in keys
                if (verdict := verdicts.get(key.key)) is None
                or verdict.verdict != Verdict.Given.APPROVED
            ],
        )
        questions = [question for key in keys if (question := question_of(key)) is not None]
        given = _given(locked, by)
        wrong = sum(not q.question.answer.is_right(given[q.id]) for q in questions)
        event = move.done(
            by=by,
            revision=current.number,
            reason=why,
            self_approved=own,
            approval=drafts.Approval(answered=len(questions), wrong=wrong, blocks=len(keys)),
        )
        if found is not None:
            found.decision = event
            found.save(update_fields=["decision"])
    return locked
