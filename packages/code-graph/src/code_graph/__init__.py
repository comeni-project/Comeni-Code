"""The cycles of a graph given as each id's successors.

Every elementary cycle can be exponentially many, so a tangle (a group of ids that all reach each
other) is reported once, by one whole ring through its alphabetically first id. Ids and successors
are visited in sorted order: the same graph always gives the same rings.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

type Edges = Mapping[str, Sequence[str]]


@dataclass(frozen=True)
class Ring:
    """One way round a tangle, ending where it began, and how many more ids the tangle holds."""

    ids: tuple[str, ...]
    more: int

    def __str__(self) -> str:
        return " → ".join(self.ids)


def rings(graph: Edges) -> list[Ring]:
    """One ring per tangle, in the order of their first ids; an id that follows itself is one."""
    found = []
    for tangle in sorted(_tangles(graph)):
        start = tangle[0]
        if len(tangle) == 1 and start not in graph.get(start, ()):
            continue
        ring = _shortest_ring(graph, start, set(tangle))
        found.append(Ring(tuple(ring), len(tangle) - (len(ring) - 1)))
    return found


def _tangles(graph: Edges) -> list[list[str]]:
    """Tarjan's algorithm, iteratively, so a deep chain cannot hit Python's recursion limit.

    Each group is sorted, and nodes and neighbours are visited in sorted order.
    """
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    groups: list[list[str]] = []
    counter = 0

    def visit(node: str) -> None:
        nonlocal counter
        index[node] = low[node] = counter
        counter += 1
        stack.append(node)
        on_stack.add(node)

    for start in sorted(graph):
        if start in index:
            continue
        visit(start)
        work = [(start, iter(sorted(graph.get(start, []))))]
        while work:
            node, successors = work[-1]
            descended = False
            for successor in successors:
                if successor not in index:
                    visit(successor)
                    work.append((successor, iter(sorted(graph.get(successor, [])))))
                    descended = True
                    break
                if successor in on_stack:
                    low[node] = min(low[node], index[successor])
            if descended:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                group: list[str] = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    group.append(member)
                    if member == node:
                        break
                groups.append(sorted(group))
    return groups


def _shortest_ring(graph: Edges, start: str, members: set[str]) -> list[str]:
    """The shortest way from `start` back to itself inside `members`, ending where it began.

    Breadth-first over sorted neighbours, so the same tangle always gives the same ring.
    """
    parent: dict[str, str] = {}
    frontier = [start]
    seen = {start}
    while frontier:
        following: list[str] = []
        for node in frontier:
            for successor in sorted(graph.get(node, [])):
                if successor not in members:
                    continue
                if successor == start:
                    chain = [node]
                    while chain[-1] != start:
                        chain.append(parent[chain[-1]])
                    return [*reversed(chain), start]
                if successor not in seen:
                    seen.add(successor)
                    parent[successor] = node
                    following.append(successor)
        frontier = following
    return [start]
