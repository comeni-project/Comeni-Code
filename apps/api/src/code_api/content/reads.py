"""What the content endpoints read from the index, and how a miss is answered (spec M4R.4).

The views call these and return what they give; nothing here knows a URL. Each read keeps its query
count whatever the content's size. M4.4's drafts read through here too, so a node can come from a
draft or from the index in one place.
"""

import logging
from collections.abc import Sequence
from typing import Any

from django.db.models import Count, Prefetch
from ninja import Status

from code_api.content import problems
from code_api.content.models import (
    ExamQuestion,
    IndexBuild,
    Link,
    Node,
    NodeFigure,
    NodeImage,
    NodeProblem,
    Question,
    Region,
    Resource,
)
from code_api.content.numbers import number_from
from code_api.content.schemas import (
    AnyBlockOut,
    CalloutBlockOut,
    ExamOptionOut,
    ExampleBlockOut,
    ExamPoolOut,
    ExamQuestionOut,
    ExploreTopicOut,
    FigureBlockOut,
    FigureOut,
    FigureSourceOut,
    ImageBlockOut,
    ImageRecordOut,
    LearnerProblemOut,
    MathBlockOut,
    Message,
    NeighbourOut,
    NodeOut,
    OptionOut,
    ProblemBlockOut,
    ProviderOut,
    QuestionOut,
    RegionOut,
    ResourceOut,
    ResultOut,
    RouteOut,
    SearchOut,
    SequenceBlockOut,
    SideCardOut,
    SpanOut,
    StopOut,
    TextBlockOut,
    TopicPoolOut,
    TryBlockOut,
)
from code_api.content.snapshot import exam_question
from code_figures import derived
from code_schema import (
    Block,
    Callout,
    ChoiceAnswer,
    Example,
    Figure,
    FigureFile,
    Image,
    Level,
    Math,
    NumberAnswer,
    OrderAnswer,
    SequenceAnswer,
    SequenceBlock,
    Text,
    Try,
    block_from_json,
)
from code_schema import (
    ExamQuestion as AskedQuestion,
)
from code_schema.blocks import ProblemBlock
from code_schema.figure_answers import option_figures
from code_schema.variants import Drawn, draw
from code_weaver.find import Target, find
from code_weaver.graph import Graph, Need, Topic
from code_weaver.weave import weave


def unbuilt() -> Status[Message] | None:
    """The 503 when no build was ever applied, else nothing. Only a miss pays for this query."""
    if IndexBuild.objects.filter(outcome=IndexBuild.Outcome.APPLIED).exists():
        return None
    return Status(503, Message(detail="The index has not been built yet.", code="CA0001"))


def missing(ids: Sequence[str]) -> Status[Message]:
    """A miss: the 503 before any build, else the 404 naming what was asked for (M1P5.3)."""
    if (never := unbuilt()) is not None:
        return never
    named = ", ".join(f"'{node_id}'" for node_id in ids)
    detail = f"No topic with id {named}. It may have been removed or renamed."
    return Status(404, Message(detail=detail, code="CA0002"))


def _region(region: Region) -> RegionOut:
    return RegionOut(id=region.id, name=region.name)


def _card(node: Node, reason: str) -> SideCardOut:
    return SideCardOut(
        id=node.id, title=node.title, level=Level(node.level), minutes=node.minutes, reason=reason
    )


def _resource(resource: Resource) -> ResourceOut:
    return ResourceOut(
        kind=resource.kind,
        provider=ProviderOut(id=resource.provider.id, name=resource.provider.name),
        url=resource.url,
        video=resource.video or None,
        part=resource.part,
        covers=resource.covers,
        licence=resource.licence,
        display=resource.display,
        level=Level(resource.level),
    )


log = logging.getLogger(__name__)


def _block(stored: dict[str, Any]) -> AnyBlockOut:
    return block_out(block_from_json(stored))


def block_out(block: Block) -> AnyBlockOut:
    match block:
        case Text(markdown=markdown):
            return TextBlockOut(kind="text", markdown=markdown)
        case Callout(kind=kind, title=title, markdown=markdown):
            return CalloutBlockOut(kind="callout", callout=kind, title=title, markdown=markdown)
        case Try(question=question):
            return TryBlockOut(kind="try", question=question)
        case SequenceBlock(letters=letters):
            return SequenceBlockOut(kind="sequence", letters=letters)
        case Math(tex=tex):
            return MathBlockOut(kind="math", tex=tex)
        case Example(title=title, markdown=markdown):
            return ExampleBlockOut(kind="example", title=title, markdown=markdown)
        case Image(file=file, caption=caption):
            return ImageBlockOut(kind="image", file=file, caption=caption)
        case Figure(file=file, caption=caption):
            return FigureBlockOut(kind="figure", file=file, caption=caption)
        case ProblemBlock():
            return ProblemBlockOut(kind="problem")


def _answer(question: Question) -> float | str | None:
    """A sequence's text or a number; another kind's answer is in its options, steps or figure."""
    if question.kind == "sequence":
        return question.answer
    return number_from(question.answer) if question.kind == "number" else None


def _question(question: Question) -> QuestionOut:
    """Each kind sends only its own answer, so the page knows which it is reading (M4Q.5)."""
    kind = question.kind
    return QuestionOut(
        id=question.question_id,
        kind=kind,
        ask=question.ask,
        options=[OptionOut(**option) for option in question.options] if kind == "choice" else None,
        answer=_answer(question),
        unit=question.unit or None,
        tolerance=number_from(question.tolerance),
        accept=list(question.accept) if kind == "sequence" else [],
        exact=question.exact,
        steps=list(question.steps) if kind == "order" else None,
        hints=list(question.hints),
        rationale=question.rationale,
        figure=question.figure,
    )


def node(node_id: str) -> NodeOut | None:
    """One node with its neighbours, resources, questions, image records and figures, in seven
    queries; None on a miss. The image files are served apart, by `image`."""
    found = Node.objects.select_related("region", "problem").filter(id=node_id).first()
    if found is None:
        return None
    out: dict[str, list[SideCardOut]] = {kind: [] for kind in Link.Kind.values}
    for link in found.links_out.select_related("target").order_by("kind", "position"):
        out[link.kind].append(_card(link.target, link.reason))
    resources = found.resources.select_related("provider").order_by("position")
    questions = found.questions.order_by("position")
    incoming = found.links_in.filter(kind=Link.Kind.NEEDS).select_related("source")
    # Sorted here, not by the database: Postgres's collation and Python's differ on case.
    needed_by = sorted(incoming, key=lambda link: (link.source.title.casefold(), link.source.id))
    # The figures the page draws: its body's, its try questions' and their options'. One only an
    # exam question places, and its computed answer, stays with the exam pool (#411, M4E.5).
    drawn = {block["file"] for block in found.blocks if block["kind"] == "figure"}
    drawn |= {question.figure for question in questions if question.figure}
    drawn |= {
        option["figure"]
        for question in questions
        for option in question.options
        if option.get("figure")
    }
    return NodeOut(
        provenance=found.provenance,
        id=found.id,
        title=found.title,
        claim=found.claim,
        region=_region(found.region),
        level=Level(found.level),
        minutes=found.minutes,
        blocks=[_block(block) for block in found.blocks],
        folder=found.folder,
        needs=out[Link.Kind.NEEDS],
        goes_deeper=out[Link.Kind.GOES_DEEPER],
        related=out[Link.Kind.RELATED],
        needed_by=[_card(link.source, link.reason) for link in needed_by],
        resources=[_resource(resource) for resource in resources],
        questions=[_question(question) for question in questions],
        images=[_image(image) for image in found.images.defer("data").order_by("position")],
        figures=[
            _figure(figure)
            for figure in found.figures.defer("text").order_by("position")
            if figure.stem in drawn
        ],
        problem=_problem(found),
    )


def _image(image: NodeImage) -> ImageRecordOut:
    return ImageRecordOut(
        file=image.file,
        alt=image.alt,
        author=image.author,
        source=image.source,
        licence=image.licence,
    )


def _figure(figure: NodeFigure) -> FigureOut:
    return FigureOut(
        stem=figure.stem,
        component=figure.component,
        alt=figure.alt,
        data=figure.data,
        derived=figure.derived,
        source=None if figure.source is None else FigureSourceOut(**figure.source),
        interact=figure.interact,
    )


def exam(node_id: str, seed: int) -> TopicPoolOut | None:
    """One node's exam pool; None on a miss (M8.3 P5)."""
    return next(iter(exams([node_id], seed)), None)


def exams(node_ids: Sequence[str], seed: int) -> list[TopicPoolOut]:
    """The exam pools of the nodes there are, in the order asked: each in its file's order, its
    varied questions drawn from `seed` (M8.6 spec, V4), with the figures and images it places. In
    four queries, however many (M8.7 spec, S6)."""
    rows = Node.objects.only("id", "level").prefetch_related(
        Prefetch("exam", ExamQuestion.objects.order_by("position")),
        Prefetch("figures", NodeFigure.objects.defer("text").order_by("position")),
        Prefetch("images", NodeImage.objects.defer("data").order_by("position")),
    )
    found = {row.id: row for row in rows.filter(id__in=node_ids)}
    return [_pool(found[node_id], seed) for node_id in dict.fromkeys(node_ids) if node_id in found]


def _pool(node: Node, seed: int) -> TopicPoolOut:
    drawn = [made for row in node.exam.all() if (made := _drawn(node.id, row, seed)) is not None]
    figures = [_figure(figure) for figure in node.figures.all()]
    pool = pool_out(drawn, node.level, figures, [_image(image) for image in node.images.all()])
    return TopicPoolOut(node=node.id, **dict(pool))


def _drawn(node_id: str, row: ExamQuestion, seed: int) -> Drawn | None:
    """The question at `seed`; None, and a line in the log, when its kit cannot draw it: a release
    changed the kit under the index, and the rest of the pool still stands."""
    try:
        return draw(exam_question(row), seed)
    except Exception:  # noqa: BLE001 — the pool answers without it, as a page does its problem (#428)
        log.exception("the exam question %s of %s cannot be drawn", row.question_id, node_id)
        return None


def pool_out(
    drawn: Sequence[Drawn],
    level: str,
    figures: Sequence[FigureOut],
    images: Sequence[ImageRecordOut],
) -> ExamPoolOut:
    """Questions as a page asks them, with those of `figures` and `images` they place, and the
    figures they drew."""
    asked = [one.question for one in drawn]
    stems = [block for question in asked for block in question.blocks]
    placed = {block.file for block in stems if isinstance(block, Figure)}
    placed |= {stem for question in asked for stem in option_figures(question.answer)}
    shown = {block.file for block in stems if isinstance(block, Image)}
    return ExamPoolOut(
        questions=[_exam_question(question, level) for question in asked],
        figures=[figure for figure in figures if figure.stem in placed]
        + [drawn_figure(figure) for one in drawn for figure in one.figures],
        images=[image for image in images if image.file in shown],
    )


def drawn_figure(figure: FigureFile) -> FigureOut:
    return FigureOut(
        stem=figure.stem,
        component=figure.component,
        alt=figure.alt,
        data=dict(figure.data),
        derived=derived(figure.component, figure.data),
        source=None,
    )


def _exam_question(question: AskedQuestion, level: str) -> ExamQuestionOut:
    """A drawn question, each kind with only its own answer (M4Q.5)."""
    answer = question.answer
    number = answer if isinstance(answer, NumberAnswer) else None
    typed = answer if isinstance(answer, SequenceAnswer) else None
    return ExamQuestionOut(
        id=question.id,
        kind=question.kind,
        title=question.title,
        claim=question.claim,
        stem=[block_out(block) for block in question.blocks],
        options=(
            [
                ExamOptionOut(
                    text=option.text,
                    right=option.right,
                    figure=option.figure,
                    misconception=option.misconception or None,
                )
                for option in answer.options
            ]
            if isinstance(answer, ChoiceAnswer)
            else None
        ),
        answer=number.value if number else typed.value if typed else None,
        unit=(number.unit or None) if number else None,
        tolerance=number.tolerance if number else None,
        accept=list(typed.accept) if typed else [],
        exact=typed.exact if typed else False,
        steps=list(answer.steps) if isinstance(answer, OrderAnswer) else None,
        level=question.level or Level(level),
        rationale=question.rationale,
    )


def _problem(found: Node) -> LearnerProblemOut | None:
    """The node's problem for its page, read as stored (M6LP.2); None for a node with none."""
    try:
        row = found.problem
    except NodeProblem.DoesNotExist:
        return None
    try:
        problem = problems.stored(row)
        shown = problems.shown(problem).model_dump()
        return LearnerProblemOut(**shown, version=problems.version(problem))
    except Exception:  # noqa: BLE001 — the page reads without its problem (#428)
        log.exception("the problem of %s cannot run; its page goes without it", found.id)
        return None


def image(node_id: str, file: str) -> tuple[bytes, str] | None:
    """A landed node's image file and its media type (M6IM.3); None on a miss."""
    found = NodeImage.objects.filter(node_id=node_id, file=file).first()
    return None if found is None else (bytes(found.data), found.media_type)


Index = tuple[dict[str, Node], dict[str, Region], Graph, dict[str, int]]


def _index() -> Index:
    """The index as rows, the weaver's graph and each exam pool's size, in four queries.

    The whole index per request is the MVP's bargain (M2P4.3), to be replaced by a cache per index
    digest or by weaving in the database when the content grows.
    """
    regions = {region.id: region for region in Region.objects.order_by("position")}
    nodes = {row.id: row for row in Node.objects.all()}
    needs: dict[str, list[Need]] = {node_id: [] for node_id in nodes}
    links = Link.objects.filter(kind=Link.Kind.NEEDS).order_by("source_id", "position")
    for link in links:
        needs[link.source_id].append(Need(node=link.target_id, reason=link.reason))
    topics = [
        Topic(id=row.id, region=row.region_id, level=Level(row.level), needs=tuple(needs[row.id]))
        for row in nodes.values()
    ]
    levels = [level.value for level in Level]
    held = ExamQuestion.objects.values_list("node_id").annotate(held=Count("id")).order_by()
    return nodes, regions, Graph(topics, list(regions), levels), dict(held)


def route(goals: Sequence[str], known: Sequence[str], forgotten: Sequence[str] = ()) -> RouteOut:
    """The woven route to `goals`, each stop with why it is there; one that is there because it
    was forgotten may have nothing on the route that needs it (#549).

    Raises `code_weaver.weave.UnknownGoal` for a goal the index does not hold.
    """
    return _route(_index(), goals, known, forgotten)


def routes(asked: Sequence[tuple[Sequence[str], Sequence[str]]]) -> list[RouteOut | None]:
    """Several routes woven over one load of the index; None where a goal is not held."""
    index = _index()
    woven: list[RouteOut | None] = []
    for goals, known in asked:
        try:
            woven.append(_route(index, goals, known))
        except ValueError, LookupError:
            woven.append(None)
    return woven


def _route(
    index: Index, goals: Sequence[str], known: Sequence[str], forgotten: Sequence[str] = ()
) -> RouteOut:
    nodes, regions, graph, pools = index
    woven = weave(graph, goals, known=known, forgotten=forgotten)
    held = [topic for topic in dict.fromkeys(known) if topic in nodes and topic not in woven.stops]
    stops = [
        StopOut(
            id=nodes[stop].id,
            title=nodes[stop].title,
            claim=nodes[stop].claim,
            level=Level(nodes[stop].level),
            minutes=nodes[stop].minutes,
            region=_region(regions[nodes[stop].region_id]),
            needed_by=[
                NeighbourOut(
                    id=nodes[entry.node].id,
                    title=nodes[entry.node].title,
                    level=Level(nodes[entry.node].level),
                    reason=entry.reason,
                )
                for entry in woven.needed_by[stop]
            ],
            exam=pools.get(stop, 0),
        )
        for stop in woven.stops
    ]
    return RouteOut(
        goals=list(woven.goals),
        known=held,
        stops=stops,
        span=SpanOut(lowest=Level(woven.span[0]), highest=Level(woven.span[1])),
        minutes=sum(nodes[stop].minutes for stop in woven.stops),
        total=len(weave(graph, goals).stops),
    )


def search(words: str, limit: int) -> SearchOut:
    """The candidates for `words`, ranked by `code_weaver.find`, in one query."""
    rows = {
        row.id: row
        for row in Node.objects.select_related("region").only(
            "id", "title", "claim", "level", "minutes", "region__id", "region__name"
        )
    }
    found = find(
        (Target(id=row.id, title=row.title, claim=row.claim) for row in rows.values()),
        words,
        limit=limit,
    )
    return SearchOut(
        query=words,
        unmatched=list(found.unmatched),
        results=[_result(row) for row in (rows[identifier] for identifier in found.ids)],
    )


def _result(row: Node) -> ResultOut:
    return ResultOut(
        id=row.id,
        title=row.title,
        claim=row.claim,
        level=Level(row.level),
        minutes=row.minutes,
        region=_region(row.region),
    )


def topics(node_ids: Sequence[str]) -> list[ResultOut]:
    """These topics as search gives them, in the order asked; one that is gone is left out."""
    rows = {row.id: row for row in Node.objects.select_related("region").filter(id__in=node_ids)}
    return [_result(rows[node_id]) for node_id in dict.fromkeys(node_ids) if node_id in rows]


def explore() -> list[ExploreTopicOut]:
    """Every topic, by subject in regions.yaml's order, then from the first level up."""
    needs: dict[str, list[str]] = {}
    links = Link.objects.filter(kind=Link.Kind.NEEDS).order_by("source_id", "position")
    for source, target in links.values_list("source_id", "target_id"):
        needs.setdefault(source, []).append(target)
    rank = {level.value: at for at, level in enumerate(Level)}
    rows = sorted(
        Node.objects.select_related("region").defer("blocks"),
        key=lambda row: (row.region.position, rank[row.level], row.title),
    )
    return [
        ExploreTopicOut(**_result(row).model_dump(), needs=needs.get(row.id, [])) for row in rows
    ]
