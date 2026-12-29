"""Every answer the content endpoints give, in one place (spec M4R.4).

The views import their schemas from here, never from one another. The names are the API's: they are
what openapi.json and the web app's generated types call them.
"""

from typing import Any, Self

from ninja import Schema

from code_schema import ExamQuestion, ImageRecord, Level, Region, Resource, TryQuestion
from code_schema.answers import AnswerKind
from code_schema.blocks import AnyBlock
from code_schema.figures import FigureFile, FigureSource
from code_schema.node import CORE_FIELDS, NodeFields
from code_schema.provenance import Provenance


class NeighbourOut(Schema):
    """A neighbour as a card: enough for a node page's side panel (L5) without another request."""

    id: str
    title: str
    level: Level
    reason: str


class SideCardOut(NeighbourOut):
    """A neighbour on the node page, with its time: the L5 side column's *level · N min*."""

    minutes: int


class ProviderOut(Schema):
    """The name a page shows for a resource's provider."""

    id: str
    name: str


class FigureOut(Schema):
    """A figure's file, read: its component, alt text and data, and what its component computes
    from the data (`derived`, as a track's lanes); a figure block names it by stem (M6FG.5)."""

    stem: str
    component: str
    alt: str
    data: dict[str, Any]
    derived: dict[str, Any]
    source: FigureSource | None
    # Its task, when it asks a question; `derived.answer` then holds what is right (M6FA.1).
    interact: dict[str, Any] | None = None

    @classmethod
    def of(cls, figure: FigureFile, *, keyed: bool = True, **more: Any) -> Self:
        """`keyed`: with what a task makes right (`derived.answer`); a reviewer's question figure
        goes without it until they answer (#414)."""
        computed = dict(figure.derived)  # worked out as it was read (N3)
        if not keyed:
            computed.pop("answer", None)
        return cls(
            stem=figure.stem,
            component=figure.component,
            alt=figure.alt,
            data=dict(figure.data),
            derived=computed,
            source=figure.source,
            interact=None if figure.interact is None else dict(figure.interact),
            **more,
        )


class ProblemShownOut(Schema):
    """What a page shows of a node's problem (M6LP.2): never its params, its mistakes' names, its
    rationale or an answer. `callouts` are the titles a wrong answer may name; `size` the kit's
    cost at the problem's params, in bytes."""

    title: str
    rung: int
    statement: str
    given: str
    returns: str
    sample_dataset: str
    sample_output: str
    hints: list[str]
    callouts: list[str]
    kit: str
    size: int


class LearnerProblemOut(ProblemShownOut):
    """The problem on a learner's page, with the version its datasets are made from (M6LP.2)."""

    version: str


class AnswerIn(Schema):
    """A learner's answer (M6LP.4). The seed is digits, as a JSON number loses them past 2**53."""

    seed: str
    version: str
    answer: str


class AnswerOut(Schema):
    """The kit's verdict: never the answer; the rationale only when right (M6LP.4)."""

    right: bool
    said: str
    callouts: list[str]
    rationale: str | None


class NodeFieldsSchema(Schema):
    """A node's own fields as Studio sends and takes them: `CORE_FIELDS`, held to the record by a
    test (second audit, part 8, R1). A shape that carries them inherits this one."""

    title: str
    claim: str
    region: str
    level: Level
    minutes: int

    def record(self) -> NodeFields:
        return NodeFields(**{name: getattr(self, name) for name in CORE_FIELDS})


class NodeOut(Schema):
    provenance: Provenance | None = None

    id: str
    title: str
    claim: str
    region: Region
    level: Level
    minutes: int
    blocks: list[AnyBlock]
    folder: str
    needs: list[SideCardOut]
    goes_deeper: list[SideCardOut]
    related: list[SideCardOut]
    needed_by: list[SideCardOut]
    resources: list[Resource]
    providers: list[ProviderOut]  # the names of the resources' providers
    questions: list[TryQuestion]
    images: list[ImageRecord] = []  # each file's credit; the file at /images/{file} (M6IM.5)
    figures: list[FigureOut] = []  # the figures its page draws (M6FG.5)
    problem: LearnerProblemOut | None = None  # where its block sits in `blocks` (M6LP.2)


class ExamPoolOut(Schema):
    """A node's exam pool, its answers included: exam answers are not a secret in v1, so the
    browser grades (M4E.6, M8.3 P5). With the figures and images its stems and options place."""

    questions: list[ExamQuestion]
    level: Level  # a question's own when it names none
    figures: list[FigureOut]
    images: list[ImageRecord]


class TopicPoolOut(ExamPoolOut):
    """One of several pools a self-test is put together from (M8.7 spec, S6)."""

    node: str


class StopOut(Schema):
    """A stop as the Route board draws it (L4), with why it is on this route (M2P2.2)."""

    id: str
    title: str
    # The panel's first line, and the page's outcome sentence when the stop is the goal (M3P4.1).
    claim: str
    level: Level
    minutes: int
    region: Region
    needed_by: list[NeighbourOut]
    exam: int = 0  # how many exam questions it holds: what placement can ask (M8.3 P5)


class SpanOut(Schema):
    lowest: Level
    highest: Level


class RouteOut(Schema):
    goals: list[str]
    known: list[str]
    stops: list[StopOut]
    span: SpanOut
    minutes: int
    missing_goals: list[str] = []
    total: int = 0  # the whole route's stops, what is known included (M8.8 spec, H5)


class ResultOut(Schema):
    """A candidate as the Start board's *Is this what you mean?* panel shows it (L1)."""

    id: str
    title: str
    claim: str
    level: Level
    minutes: int
    region: Region


class ExploreTopicOut(ResultOut):
    """A topic as Explore lists it, with the topics it needs, by id (M8.9 spec, X5)."""

    needs: list[str]


class SearchOut(Schema):
    query: str
    # The words that matched nothing anywhere, so the page can name them (M3P2.2).
    unmatched: list[str]
    results: list[ResultOut]


class GoalSuggestIn(Schema):
    query: str


# ── The kits Studio offers (M6PB.4; M8.6, V6) ──


class KitMistakeOut(Schema):
    name: str
    says: str


class QuestionKitOut(Schema):
    """A question kit, as the exam builder offers it (M8.6 spec, V6)."""

    name: str
    kind: AnswerKind
    about: str
    slots: list[str]
    params_schema: dict[str, Any]
    example: dict[str, Any]


class ProblemKitOut(Schema):
    """A problem kit as the builder offers it (M6PB.4)."""

    name: str
    rung: int
    about: str
    params_schema: dict[str, Any]  # `schema` would shadow pydantic's own
    mistakes: list[KitMistakeOut]
    example: dict[str, Any]
    sample_dataset: str
    sample_output: str
