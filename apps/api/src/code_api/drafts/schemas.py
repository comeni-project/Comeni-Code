"""What the API sends of a draft (part 10 spec, A3.3): its page declares every part it shows, and
the apps that know a part fill it, as `DraftPart`s (A3.6), for any number of drafts at once."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Self
from uuid import UUID

from ninja import Schema

from code_api.accounts.schemas import MemberOut
from code_api.content import services as live
from code_api.content.schemas import FigureOut, ProblemShownOut
from code_api.content.services import shown
from code_api.drafts.services import Draft, DraftState, Look, looks, parts
from code_api.errors import ItemOut, ProblemOut
from code_schema import (
    ExamQuestion,
    FigureFile,
    ImageRecord,
    Level,
    Link,
    Node,
    Resource,
    TryQuestion,
)
from code_schema.blocks import AnyBlock
from code_schema.problem_file import ProblemFile
from code_schema.provenance import Provenance


class StudioFigureOut(FigureOut):
    """A figure as the workbench edits it: read, and its file's text as written (M6FG.5)."""

    text: str


def figure_out(figure: FigureFile, *, keyed: bool = True) -> StudioFigureOut:
    return StudioFigureOut.of(figure, keyed=keyed, text=figure.text)


class MappedMistakeOut(Schema):
    name: str
    callout: str


class NodeProblemOut(ProblemShownOut):
    """A node's problem as Studio edits it (M6PR.6): its file as written, and what the page shows
    of it (M6LP.5), the sample computed from its seed. No version: a draft is in no index. The
    rationale and which mistake names which callout are for Review (M6PB.6), never a learner."""

    text: str
    rationale: str
    mistakes: list[MappedMistakeOut]


def problem_out(problem: ProblemFile | None) -> NodeProblemOut | None:
    if problem is None:
        return None
    return NodeProblemOut(
        **shown(problem).model_dump(),
        text=problem.text,
        rationale=problem.rationale,
        mistakes=[
            MappedMistakeOut(name=name, callout=callout)
            for name, callout in problem.mistakes.items()
        ],
    )


class DraftNodeOut(Schema):
    provenance: Provenance | None = None

    title: str
    claim: str
    region: str
    level: Level
    minutes: int
    needs: list[Link]
    goes_deeper: list[Link]
    related: list[Link]
    blocks: list[AnyBlock]
    resources: list[Resource]
    questions: list[TryQuestion]
    exam: list[ExamQuestion]
    approved: list[str] = []  # the exam questions the live index holds unchanged (M4Q.5)
    images: list[ImageRecord] = []  # each file's credit (M6.3 spec, M6IM.1)
    figures: list[StudioFigureOut] = []  # each figure file, read, with its text (M6FG.5)
    problem: NodeProblemOut | None = None  # problem.yaml and its computed sample (M6PR.6)


def _filled(drafts: Sequence[Draft], shape: type[Schema]) -> dict[int, dict[str, Any]]:
    """What each registered part says of each draft, for the fields `shape` has."""
    said: dict[int, dict[str, Any]] = {draft.pk: {} for draft in drafts}
    for part in parts():
        if part.field in shape.model_fields:
            for key, value in part.fill(drafts).items():
                said[key][part.field] = value
    return said


class DraftSummaryOut(Schema):
    public_id: UUID
    node_id: str
    folder: str
    state: DraftState
    base_digest: str
    revision: int
    # The revision under review or approved; null while open or discarded (M4R.6).
    submitted_revision: int | None
    contributors: list[MemberOut]
    # The live landing the draft is in, if any (M4.6 spec, M4L.5).
    landing: UUID | None = None

    @classmethod
    def seen(cls, look: Look, filled: Mapping[str, Any]) -> DraftSummaryOut:
        draft, number = look.draft, look.revision.number
        under_review = draft.state in (Draft.State.SUBMITTED, Draft.State.APPROVED)
        return DraftSummaryOut(
            public_id=draft.public_id,
            node_id=draft.node_id,
            folder=draft.folder,
            state=DraftState(draft.state),
            base_digest=draft.base_digest,
            revision=number,
            submitted_revision=number if under_review else None,
            contributors=[MemberOut.of(user) for user in look.contributors],
            landing=filled.get("landing"),
        )

    @classmethod
    def many(cls, drafts: Sequence[Draft]) -> list[DraftSummaryOut]:
        """A list of drafts, at the same cost for one as for many (part 10 spec, A4)."""
        seen, filled = looks(drafts), _filled(drafts, cls)
        return [cls.seen(seen[draft], filled[draft.pk]) for draft in drafts]


class RequestOut(Schema):
    key: str
    kind: str
    note: str
    now: str | None  # its key in the latest revision; null when the author deleted that block


class RequestsOut(Schema):
    """The last send back, while the draft has not been submitted again (M4.9a spec, M4V.4)."""

    by: MemberOut | None
    at: datetime
    reason: str
    items: list[RequestOut]


class DraftOut(DraftSummaryOut):
    """The node, or null with `problems` when its latest revision no longer reads against the
    index's registries (#173)."""

    node: DraftNodeOut | None
    problems: list[ProblemOut]
    requests: RequestsOut | None = None

    @classmethod
    def of(cls, draft: Draft) -> Self:
        """The draft's page, each exam question compared with the live index's (M4Q.5)."""
        look, filled = Look(draft), _filled([draft], cls)[draft.pk]
        node, problems = look.read
        landed = live.node(draft.node_id)
        pool = {} if landed is None else {question.id: question for question in landed.exam}
        return cls(
            **DraftSummaryOut.seen(look, filled).model_dump(),
            node=None if node is None else node_out(node, pool),
            problems=[ProblemOut.of(problem) for problem in problems],
            requests=filled.get("requests"),
        )


class RevisionOut(Schema):
    number: int
    saved_by: MemberOut | None
    saved_at: datetime
    change: str


class FilesOut(Schema):
    """A revision's text files by their path in its folder, exactly as they would land."""

    number: int
    texts: dict[str, str]


def node_out(node: Node, live: Mapping[str, ExamQuestion] | None = None) -> DraftNodeOut:
    held = live or {}
    return DraftNodeOut(
        provenance=node.provenance,
        title=node.title,
        claim=node.claim,
        region=node.region,
        level=node.level,
        minutes=node.minutes,
        needs=list(node.needs),
        goes_deeper=list(node.goes_deeper),
        related=list(node.related),
        blocks=list(node.blocks),
        resources=list(node.resources),
        questions=list(node.questions),
        exam=list(node.exam),
        approved=[q.id for q in node.exam if held.get(q.id) == q],
        images=list(node.images),
        figures=[figure_out(figure) for figure in node.figures],
        problem=problem_out(node.problem),
    )


class VerifyOut(Schema):
    """`clean` when no problem refuses; warnings may still be listed (M4W.5)."""

    clean: bool
    problems: list[ProblemOut]


class QuestionChecksOut(Schema):
    """One exam question's checks (M4P.4)."""

    id: str
    items: list[ItemOut]


class ChecklistOut(Schema):
    """The checklist, the problems behind it and each exam question's checks, so Checks is one
    request (M4K.6, M4P.4)."""

    passed: bool
    items: list[ItemOut]
    problems: list[ProblemOut] = []
    questions: list[QuestionChecksOut] = []


class EventOut(Schema):
    """One entry of a draft's log (M4R.5)."""

    kind: str
    by: MemberOut | None
    at: datetime
    revision: int | None
    reason: str
    self_approved: bool
    answered: int | None
    wrong: int | None
    blocks: int | None
