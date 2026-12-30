"""What the content endpoints read from the live index, and how a miss is answered (spec M4R.4).

The views call these and return what they give; nothing here knows a URL. Every read is of the
live index in memory (`live.py`), so none costs a query but the build's id.
"""

import logging
from collections.abc import Collection, Mapping, Sequence

from code_api.content import live, problems
from code_api.content.live import LiveIndex
from code_api.content.schemas import (
    ExamPoolOut,
    ExploreTopicOut,
    FigureOut,
    LearnerProblemOut,
    NeighbourOut,
    NodeOut,
    ProviderOut,
    ResultOut,
    RouteOut,
    SearchOut,
    SideCardOut,
    SpanOut,
    StopOut,
    TopicPoolOut,
)
from code_api.errors import DomainError
from code_schema import ImageRecord, Level, Link, Node
from code_schema.exam import Drawn, draw
from code_weaver.find import Target, find
from code_weaver.weave import weave

log = logging.getLogger(__name__)


class NotBuilt(DomainError):
    code, status = "CA0001", 503
    says = "The index has not been built yet."


class NoSuchTopic(DomainError):
    code, status = "CA0002", 404

    def __init__(
        self,
        ids: Sequence[str],
        removed: Collection[str] = (),
        later: Mapping[str, str] | None = None,
    ) -> None:
        def named(among: list[str]) -> str:
            return ", ".join(f"'{node_id}'" for node_id in among)

        ids_of = later or {}
        gone = [name for name in ids if name in removed]
        never = [name for name in ids if name not in removed and name not in ids_of]
        said = [f"No topic with id {named(never)}."] if never else []
        if gone:
            said.append(f"{named(gone)} {'was' if len(gone) == 1 else 'were'} removed.")
        said += [f"'{name}' is a later name of '{ids_of[name]}'." for name in ids if name in ids_of]
        super().__init__(" ".join(said))


class BlankSearch(DomainError):
    code, status = "CA0003", 422
    says = "A search needs a word."


def require_built() -> None:
    """Refused when no build was ever applied."""
    if live.current().build is None:
        raise NotBuilt()


def missing(ids: Sequence[str]) -> NoSuchTopic:
    """What a miss raises: the 503 before any build, else the 404 naming what was asked for
    (M1P5.3)."""
    require_built()
    index = live.current()
    asked = {name: index.names[name] for name in ids if name in index.names}
    return NoSuchTopic(
        ids,
        removed=[name for name, node_id in asked.items() if node_id not in index.nodes],
        later={name: node_id for name, node_id in asked.items() if node_id in index.nodes},
    )


def _card(node: Node, link: Link) -> SideCardOut:
    return SideCardOut(
        id=node.id, title=node.title, level=node.level, minutes=node.minutes, reason=link.reason
    )


def node(node_id: str) -> NodeOut | None:
    """One node with its neighbours, as its page reads it, by any name it has had (self-hosting
    part 3, I7): the answer's id is the one to use. None on a miss. Its image files are
    served apart, by `image`."""
    index = live.current()
    found = index.nodes.get(index.id_of(node_id))
    if found is None:
        return None
    nodes = index.nodes
    # Sorted here, as a person reads them: by title, case aside.
    needed_by = sorted(
        index.needed_by[found.id], key=lambda pair: (pair[0].title.casefold(), pair[0].id)
    )
    # The figures the page draws: its body's and its try questions'. One only an exam question
    # places, and its computed answer, stays with the exam pool (#411, M4E.5).
    drawn = {stem for block in found.blocks for stem in block.figures}
    drawn |= {stem for question in found.questions for stem in question.figures}
    providers = dict.fromkeys(resource.provider for resource in found.resources)
    return NodeOut(
        provenance=found.provenance,
        id=found.id,
        title=found.title,
        claim=found.claim,
        region=index.regions[found.region],
        level=found.level,
        minutes=found.minutes,
        blocks=list(found.blocks),
        folder=index.folders[found.id],
        needs=[_card(nodes[link.node], link) for link in found.needs],
        goes_deeper=[_card(nodes[link.node], link) for link in found.goes_deeper],
        related=[_card(nodes[link.node], link) for link in found.related],
        needed_by=[_card(source, link) for source, link in needed_by],
        resources=list(found.resources),
        providers=[ProviderOut(id=p, name=index.providers[p].name) for p in providers],
        questions=list(found.questions),
        images=list(found.images),
        figures=[FigureOut.of(figure) for figure in found.figures if figure.stem in drawn],
        problem=_problem(found),
    )


def exam(node_id: str, seed: int) -> TopicPoolOut | None:
    """One node's exam pool; None on a miss (M8.3 P5)."""
    return next(iter(exams([node_id], seed)), None)


def exams(node_ids: Sequence[str], seed: int) -> list[TopicPoolOut]:
    """The exam pools of the nodes there are, in the order asked: each in its file's order, its
    varied questions drawn from `seed` (M8.6 spec, V4), with the figures and images it places
    (M8.7 spec, S6)."""
    nodes = live.current().nodes
    return [
        TopicPoolOut(node=node_id, **dict(_pool(nodes[node_id], seed)))
        for node_id in dict.fromkeys(node_ids)
        if node_id in nodes
    ]


def _pool(node: Node, seed: int) -> ExamPoolOut:
    drawn = [made for question in node.exam if (made := _drawn(node, question, seed)) is not None]
    return pool_out(drawn, node.level, node)


def _drawn(node: Node, question: object, seed: int) -> Drawn | None:
    """The question at `seed`; None, and a line in the log, when its kit cannot draw it: a release
    changed the kit under the index, and the rest of the pool still stands."""
    try:
        return draw(question, seed)  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001 — the pool answers without it, as a page does its problem (#428)
        log.exception("an exam question of %s cannot be drawn", node.id)
        return None


def pool_out(drawn: Sequence[Drawn], level: Level, node: Node) -> ExamPoolOut:
    """Questions as a page asks them, with those of the node's figures and images they place,
    and the figures they drew."""
    asked = [one.question for one in drawn]
    placed = {stem for question in asked for stem in question.figures}
    shown = {file for question in asked for block in question.stem for file in block.images}
    images: list[ImageRecord] = [image for image in node.images if image.file in shown]
    return ExamPoolOut(
        questions=asked,
        level=level,
        figures=[FigureOut.of(figure) for figure in node.figures if figure.stem in placed]
        + [FigureOut.of(figure) for one in drawn for figure in one.figures],
        images=images,
    )


def _problem(found: Node) -> LearnerProblemOut | None:
    """The node's problem for its page (M6LP.2); None for a node with none."""
    if found.problem is None:
        return None
    try:
        shown = problems.shown(found.problem).model_dump()
        return LearnerProblemOut(**shown, version=problems.version(found.problem))
    except Exception:  # noqa: BLE001 — the page reads without its problem (#428)
        log.exception("the problem of %s cannot run; its page goes without it", found.id)
        return None


def route(goals: Sequence[str], known: Sequence[str], forgotten: Sequence[str] = ()) -> RouteOut:
    """The woven route to `goals`, each stop with why it is there; one that is there because it
    was forgotten may have nothing on the route that needs it (#549).

    Raises `code_weaver.weave.UnknownGoal` for a goal the index does not hold.
    """
    return _route(live.current(), goals, known, forgotten)


def routes(asked: Sequence[tuple[Sequence[str], Sequence[str]]]) -> list[RouteOut | None]:
    """Several routes; None where a goal is not held."""
    index = live.current()
    woven: list[RouteOut | None] = []
    for goals, known in asked:
        try:
            woven.append(_route(index, goals, known))
        except ValueError, LookupError:
            woven.append(None)
    return woven


def _route(
    index: LiveIndex, goals: Sequence[str], known: Sequence[str], forgotten: Sequence[str] = ()
) -> RouteOut:
    nodes, graph = index.nodes, index.graph
    woven = weave(graph, goals, known=known, forgotten=forgotten)
    held = [topic for topic in dict.fromkeys(known) if topic in nodes and topic not in woven.stops]
    stops = [
        StopOut(
            id=stop,
            title=nodes[stop].title,
            claim=nodes[stop].claim,
            level=nodes[stop].level,
            minutes=nodes[stop].minutes,
            region=index.regions[nodes[stop].region],
            needed_by=[
                NeighbourOut(
                    id=entry.node,
                    title=nodes[entry.node].title,
                    level=nodes[entry.node].level,
                    reason=entry.reason,
                )
                for entry in woven.needed_by[stop]
            ],
            exam=len(nodes[stop].exam),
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


def result(index: LiveIndex, node: Node) -> ResultOut:
    return ResultOut(
        id=node.id,
        title=node.title,
        claim=node.claim,
        level=node.level,
        minutes=node.minutes,
        region=index.regions[node.region],
    )


def search(words: str, limit: int) -> SearchOut:
    """The candidates for `words`, ranked by `code_weaver.find`."""
    index = live.current()
    found = find(
        (
            Target(n.id, n.title, n.claim, index.folders[n.id].rsplit("/", 1)[-1])
            for n in index.nodes.values()
        ),
        words,
        limit=limit,
    )
    return SearchOut(
        query=words,
        unmatched=list(found.unmatched),
        results=[result(index, index.nodes[identifier]) for identifier in found.ids],
    )


def topics(node_ids: Sequence[str]) -> list[ResultOut]:
    """These topics as search gives them, in the order asked; one that is gone is left out."""
    index = live.current()
    return [
        result(index, index.nodes[node_id])
        for node_id in dict.fromkeys(node_ids)
        if node_id in index.nodes
    ]


def explore() -> list[ExploreTopicOut]:
    """Every topic, by subject in regions.yaml's order, then from the first level up."""
    index = live.current()
    region = {region_id: at for at, region_id in enumerate(index.regions)}
    rank = {level: at for at, level in enumerate(Level)}
    ordered = sorted(index.nodes.values(), key=lambda n: (region[n.region], rank[n.level], n.title))
    return [
        ExploreTopicOut(
            **result(index, node).model_dump(), needs=[link.node for link in node.needs]
        )
        for node in ordered
    ]
