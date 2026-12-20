"""Every answer the content endpoints give, in one place (spec M4R.4).

The views import their schemas from here, never from one another. The names are the API's: they are
what openapi.json and the web app's generated types call them.
"""

from typing import Annotated, Any, Literal

from ninja import Schema
from pydantic import Field

from code_schema import Level
from code_schema.vocabulary import AnswerKind, CalloutKind, Display, ResourceKind


class RegionOut(Schema):
    id: str
    name: str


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
    id: str
    name: str


class ResourceOut(Schema):
    """One entry of the Learn it section (M3P1.2). Our sentence and a link, never their text."""

    kind: ResourceKind
    provider: ProviderOut
    url: str
    video: str | None  # player:id, which the page plays in place (M3P5.3)
    part: str
    covers: str
    licence: str
    display: Display
    level: Level


class OptionOut(Schema):
    text: str  # "" for an option that is a figure
    right: bool
    figure: str | None = None  # a figure's stem, drawn as the option (M6FA.3)


class QuestionOut(Schema):
    """A try question, its answer included: it is formative, and the page checks it (M3P1.4).

    `options` for a choice; `answer`, a number with its unit and tolerance or a sequence's text
    with what else it accepts; `steps` for an order, in the right order — the page shuffles them
    (M4.8c spec, M4Q.5). An exam question is an `ExamQuestionOut`.
    """

    id: str
    kind: AnswerKind
    ask: str
    options: list[OptionOut] | None
    answer: float | str | None
    unit: str | None
    tolerance: float | None
    accept: list[str]
    exact: bool
    steps: list[str] | None
    hints: list[str]
    rationale: str
    figure: str | None = None  # a figure's stem, drawn above the ask (M6FG.1)


class TextBlockOut(Schema):
    kind: Literal["text"]
    markdown: str


class TryBlockOut(Schema):
    """Where a try question sits; the question itself is in `questions`."""

    kind: Literal["try"]
    question: str


class CalloutBlockOut(Schema):
    kind: Literal["callout"]
    callout: CalloutKind
    title: str
    markdown: str


class SequenceBlockOut(Schema):
    """DNA, RNA or protein letters, drawn in groups of ten (M4.8c spec, M4Q.2)."""

    kind: Literal["sequence"]
    letters: str


class MathBlockOut(Schema):
    """A display formula in TeX (M6.2 spec, M6MX.1)."""

    kind: Literal["math"]
    tex: str


class ExampleBlockOut(Schema):
    """A worked example: its title and Markdown (M6MX.2)."""

    kind: Literal["example"]
    title: str
    markdown: str


class ImageBlockOut(Schema):
    """An image from the node's images/ folder, and its caption (M6.3 spec, M6IM.1)."""

    kind: Literal["image"]
    file: str
    caption: str


class FigureBlockOut(Schema):
    """A figure from the node's figures/ folder, by its stem, and its caption (M6.4 spec, M6FG.1);
    the page joins it to the node's figures by stem, as images are joined to their records."""

    kind: Literal["figure"]
    file: str
    caption: str


class FigureSourceOut(Schema):
    """Where a figure's data came from, when it came from elsewhere (M6FG.1)."""

    title: str
    url: str | None


class FigureOut(Schema):
    """A figure's file, read: its component, alt text and data, and what its component computes
    from the data (`derived`, as a track's lanes); a figure block names it by stem (M6FG.5)."""

    stem: str
    component: str
    alt: str
    data: dict[str, Any]
    derived: dict[str, Any]
    source: FigureSourceOut | None
    # Its task, when it asks a question; `derived.answer` then holds what is right (M6FA.1).
    interact: dict[str, Any] | None = None


class ImageRecordOut(Schema):
    """An image's credit, as node.yaml records it (M6IM.1)."""

    file: str
    alt: str
    author: str
    source: str | None  # optional (#360)
    licence: str


class ProblemBlockOut(Schema):
    """Where the node's problem sits (M6PR.3); the problem itself is the node's `problem`."""

    kind: Literal["problem"]


AnyBlockOut = (
    TextBlockOut
    | TryBlockOut
    | CalloutBlockOut
    | SequenceBlockOut
    | MathBlockOut
    | ExampleBlockOut
    | ImageBlockOut
    | FigureBlockOut
    | ProblemBlockOut
)
BlockOut = Annotated[AnyBlockOut, Field(discriminator="kind")]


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


class NodeOut(Schema):
    provenance: dict[str, Any] | None = None

    id: str
    title: str
    claim: str
    region: RegionOut
    level: Level
    minutes: int
    blocks: list[BlockOut]
    folder: str
    needs: list[SideCardOut]
    goes_deeper: list[SideCardOut]
    related: list[SideCardOut]
    needed_by: list[SideCardOut]
    resources: list[ResourceOut]
    questions: list[QuestionOut]
    images: list[ImageRecordOut] = []  # each file's credit; the file at /images/{file} (M6IM.5)
    figures: list[FigureOut] = []  # each figure, read; a figure block names one by stem (M6FG.5)
    problem: LearnerProblemOut | None = None  # where its block sits in `blocks` (M6LP.2)


class ExamOptionOut(OptionOut):
    misconception: str | None  # the callout a wrong option names; None when right or plain


class ExamQuestionOut(Schema):
    """A question of a node's exam pool, its answer included: exam answers are not a secret in v1,
    so the browser grades (M4E.6, M8.3 P5). Its answer fields are a try question's."""

    id: str
    kind: AnswerKind
    title: str
    claim: str
    stem: list[BlockOut]
    options: list[ExamOptionOut] | None
    answer: float | str | None
    unit: str | None
    tolerance: float | None
    accept: list[str]
    exact: bool
    steps: list[str] | None
    level: Level  # the node's own when the question names none
    rationale: str


class ExamPoolOut(Schema):
    """A node's exam pool, with the figures and images its stems and options place."""

    questions: list[ExamQuestionOut]
    figures: list[FigureOut]
    images: list[ImageRecordOut]


class TopicPoolOut(ExamPoolOut):
    """One of several pools a self-test is put together from (M8.7 spec, S6)."""

    node: str


class Message(Schema):
    """An error answer: the sentence a person reads, and its diagnostic code (spec M4D.4)."""

    detail: str
    code: str


class StopOut(Schema):
    """A stop as the Route board draws it (L4), with why it is on this route (M2P2.2)."""

    id: str
    title: str
    # The panel's first line, and the page's outcome sentence when the stop is the goal (M3P4.1).
    claim: str
    level: Level
    minutes: int
    region: RegionOut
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
    region: RegionOut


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
