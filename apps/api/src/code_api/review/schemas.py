"""What the API sends of a review (M4.5 spec, M4R.6; M4.9a): the questions, the keys and their
verdicts, the queue."""

import logging
from dataclasses import replace
from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID

from ninja import Schema

from code_api.accounts.schemas import MemberOut
from code_api.drafts.schemas import (
    NodeProblemOut,
    RequestOut,
    RequestsOut,
    StudioFigureOut,
    figure_out,
    problem_out,
)
from code_api.review._keys import Key, Pictured
from code_api.review._steps import Answered, Reviewed, SentBack, Sheet, question_of
from code_schema import (
    Block,
    ExamQuestion,
    ImageRecord,
    Level,
    Link,
    Node,
    Resource,
    Varied,
)
from code_schema.blocks import AnyBlock
from code_schema.problem_file import ProblemFile
from code_schema.provenance import Provenance
from code_schema.questions import TryQuestion

log = logging.getLogger(__name__)


def requests_out(back: SentBack | None) -> RequestsOut | None:
    if back is None:
        return None
    return RequestsOut(
        by=None if back.event.by is None else MemberOut.of(back.event.by),
        at=back.event.at,
        reason=back.event.reason,
        items=[
            RequestOut(key=v.key, kind=v.kind, note=v.note, now=back.now.get(v.key))
            for v in back.requests
        ],
    )


# ── Review (M4.5 spec, M4R.6) ────────────────────────────────────────────────────────────────────


class ReviewQuestionOut(Schema):
    """One question of the submitted revision, as its reviewer sees it: the question whole (the
    content classes, N1.4), its answer `hidden()` and its rationale and claim held back until they
    have answered it (M4R.4; part 2 of the second audit, K3). A choice is answered by its option's
    index."""

    id: str
    pool: Literal["try", "exam"]
    question: TryQuestion | ExamQuestion
    shown: bool  # answered: the key and the rationale are in `question`
    given: Any
    right: bool | None
    variants: Varied | None = None  # it varies: what is asked is its first drawing (M8.6)


def review_question_out(answered: Answered) -> ReviewQuestionOut:
    question = answered.asked.question
    shown = answered.given is not None
    if not shown:
        # The key, and what can say it: the rationale, and an exam question's claim (what it
        # tests, which may name the answer).
        question = replace(question, answer=question.answer.hidden(), rationale="")
        if isinstance(question, ExamQuestion):
            question = replace(question, claim="")
    return ReviewQuestionOut(
        id=answered.asked.id,
        pool=answered.asked.pool,
        question=question,
        shown=shown,
        given=answered.given,
        right=answered.right,
        variants=answered.asked.varied,
    )


class ReviewFieldsOut(Schema):
    """The `node` key's content: the node's own fields and its links (M4V.1)."""

    title: str
    claim: str
    region: str
    level: Level
    minutes: int
    needs: list[Link]
    goes_deeper: list[Link]
    related: list[Link]


class ReviewContentOut(Schema):
    """A key's content, by kind (M4V.4); a question's key only once answered."""

    fields: ReviewFieldsOut | None
    block: AnyBlock | None
    resource: Resource | None
    question: ReviewQuestionOut | None
    image: ImageRecord | None = None  # an image key's record, drawn as the page draws it
    figures: list[StudioFigureOut] = []  # the figures a key shows, with their files (M6FG.5)
    problem: NodeProblemOut | None = None  # the problem key's file and sample (M6PR.6)


class JudgePartOut(Schema):
    score: int
    reason: str


class JudgeScoreOut(Schema):
    overall: int
    version: str
    model: str
    parts: dict[str, JudgePartOut]


class ReviewItemOut(ReviewContentOut):
    """One key of your review (M4V.4): its content, your verdict and note, and what it was before
    this draft when it changed (M4.9b spec, M4RS.2)."""

    key: str
    kind: str
    verdict: str | None
    note: str
    score: JudgeScoreOut | None = None
    score_agreement: bool | None = None
    change: str  # new, changed or same, against the live index
    before: ReviewContentOut | None


class QueueKeyOut(Schema):
    key: str
    kind: str
    label: str
    verdict: str | None
    answered: bool | None  # a question's: whether you answered it; null for other keys
    score: int | None = None
    score_agreement: bool | None = None


class QueuedDraftOut(Schema):
    """A draft in the review queue (M4.9b spec, M4RS.1): its keys and your verdicts, no content."""

    public_id: UUID
    node_id: str
    title: str
    revision: int
    submitted_at: datetime
    contributors: list[MemberOut]
    reads: bool
    keys: list[QueueKeyOut]


class ReviewOut(Schema):
    provenance: Provenance | None = None
    revision: int
    items: list[ReviewItemOut]


def _fields_out(node: Node) -> ReviewFieldsOut:
    return ReviewFieldsOut(
        title=node.title,
        claim=node.claim,
        region=node.region,
        level=node.level,
        minutes=node.minutes,
        needs=list(node.needs),
        goes_deeper=list(node.goes_deeper),
        related=list(node.related),
    )


def _content(key: Key, given: object | None) -> ReviewContentOut:
    """`given` is the reviewer's answer to the current question: the before's key shows only once
    there is one (M4RS.2)."""
    content = key.content
    try:
        asked = question_of(key)
    except Exception:  # noqa: BLE001 — a landed question whose kit is gone; the review still reads
        log.exception("the question %s cannot be drawn", key.key)
        asked = None
    block = content.block if isinstance(content, Pictured) else content
    record = content.record if isinstance(content, Pictured) else None
    return ReviewContentOut(
        fields=_fields_out(content) if isinstance(content, Node) else None,
        block=block if isinstance(block, Block) else None,
        resource=content if isinstance(content, Resource) else None,
        question=None if asked is None else review_question_out(Answered(asked, given, None)),
        image=record,
        figures=[
            figure_out(figure, keyed=asked is None or given is not None)
            for figure in (*key.figures, *(() if asked is None else asked.figures))
        ],
        problem=problem_out(content) if isinstance(content, ProblemFile) else None,
    )


def _review_item_out(item: Reviewed) -> ReviewItemOut:
    given = None if item.answered is None else item.answered.given
    now = _content(item.key, given)
    return ReviewItemOut(
        fields=now.fields,
        block=now.block,
        resource=now.resource,
        image=now.image,
        figures=now.figures,
        # the current question keeps its graded answer
        question=None if item.answered is None else review_question_out(item.answered),
        key=item.key.key,
        kind=item.key.kind,
        verdict=item.verdict,
        note=item.note,
        score=cast(JudgeScoreOut | None, item.score),
        score_agreement=item.score_agreement,
        change=item.change,
        before=None if item.before is None else _content(item.before, given),
    )


def review_out(sheet: Sheet) -> ReviewOut:
    node = next((i.key.content for i in sheet.items if isinstance(i.key.content, Node)), None)
    return ReviewOut(
        revision=sheet.revision,
        items=[_review_item_out(i) for i in sheet.items],
        provenance=None if node is None else node.provenance,
    )
