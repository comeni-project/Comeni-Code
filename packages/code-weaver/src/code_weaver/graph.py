"""The weaver's graph: topics, their needs, and the region and level orders (spec M2P1.2).

It is checked when it is built (M2P1.3), so a weave never fails for a reason of the graph's own.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from code_graph import rings


class GraphError(ValueError):
    """The graph is wrong. Every problem, as (code, message), in a fixed order; printed one per
    line as `CODE message`. The codes are CW codes declared in code-schema's registry (spec M4D.4);
    the weave itself imports nothing of code-schema, though its command line reads content with it.
    """

    def __init__(self, problems: Sequence[tuple[str, str]]) -> None:
        self.problems = tuple(problems)
        super().__init__("\n".join(f"{code} {message}" for code, message in self.problems))


@dataclass(frozen=True)
class Need:
    node: str
    reason: str


@dataclass(frozen=True)
class Topic:
    id: str
    region: str
    level: str
    needs: tuple[Need, ...]  # the author's order


class Graph:
    """Topics by id, and the region and level orders, lowest level first."""

    def __init__(
        self, topics: Iterable[Topic], regions: Sequence[str], levels: Sequence[str]
    ) -> None:
        by_id: dict[str, Topic] = {}
        duplicates: list[tuple[str, str]] = []
        for topic in topics:
            if topic.id in by_id:
                duplicates.append(("CW0001", f"duplicate id: {topic.id}"))
            else:
                by_id[topic.id] = topic
        known = set(regions)
        problems = duplicates
        problems += [
            ("CW0002", f"{t.id}: region {t.region} is not in the region list")
            for t in by_id.values()
            if t.region not in known
        ]
        known_levels = set(levels)
        problems += [
            ("CW0003", f"{t.id}: level {t.level} is not in the level list")
            for t in by_id.values()
            if t.level not in known_levels
        ]
        problems += [
            ("CW0004", f"{t.id}: needs {need.node}, which is not in the graph")
            for t in by_id.values()
            for need in t.needs
            if need.node not in by_id
        ]
        edges = {t.id: [n.node for n in t.needs if n.node in by_id] for t in by_id.values()}
        problems += [("CW0005", f"needs cycle: {ring}") for ring in rings(edges)]
        if problems:
            raise GraphError(problems)
        self.topics: Mapping[str, Topic] = by_id
        self.regions: tuple[str, ...] = tuple(regions)
        self.levels: tuple[str, ...] = tuple(levels)
