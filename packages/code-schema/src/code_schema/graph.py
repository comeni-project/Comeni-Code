"""The rules that need more than one node (spec M1P3.4).

Every message points at a line that exists: the missing half of a related link has no line, so
the message goes on the half that is written. A link to a node that exists but did not parse is
not checked further — that node's own problems are already reported, and one mistake should not
appear as five. A node with only warnings parsed, so its links are checked (spec M4E.4).
"""

from __future__ import annotations

import difflib
from collections.abc import Mapping

from code_graph import rings
from code_schema.files import NODE_FILE
from code_schema.node import Level, Node
from code_schema.problems import Problem

_ORDER = {level: index for index, level in enumerate(Level)}


def graph_problems(
    nodes: dict[str, Node],
    folders: dict[str, str],
    link_lines: dict[str, dict[tuple[str, str], int]],
    owners: Mapping[str, str] | None = None,
) -> list[Problem]:
    """Targets exist, related is on both nodes, goes-deeper never points down, no cycles.
    `owners` is `Names.owners`: the id behind every name of a node renamed or removed."""
    problems: list[Problem] = []
    ids = sorted(folders)

    def at(node: Node, kind: str, target: str, code: str, message: str) -> Problem:
        return Problem(
            file=f"{folders[node.id]}/{NODE_FILE}",
            field=kind,
            line=link_lines.get(node.id, {}).get((kind, target)),
            code=code,
            message=message,
        )

    for node in (nodes[node_id] for node_id in sorted(nodes)):
        for kind, link in node.links:
            target = link.node
            if target not in folders:
                message = _missing(target, owners or {}, ids)
                problems.append(at(node, kind, target, "CS0501", message))
                continue
            other = nodes.get(target)
            if other is None:
                continue
            if kind == "related" and node.id not in {peer.node for peer in other.related}:
                problems.append(
                    at(
                        node,
                        kind,
                        target,
                        "CS0502",
                        f"{target} does not list {node.id} back "
                        f"— add it to {folders[target]}/{NODE_FILE}",
                    )
                )
            if kind == "goes-deeper" and _ORDER[other.level] < _ORDER[node.level]:
                problems.append(
                    at(
                        node,
                        kind,
                        target,
                        "CS0503",
                        f"{target} is {other.level.value}, below {node.id} ({node.level.value})",
                    )
                )
    problems += _cycles(nodes, folders, link_lines)
    return problems


def _missing(target: str, owners: Mapping[str, str], ids: list[str]) -> str:
    if (node_id := owners.get(target)) is not None:
        if node_id not in ids:
            return f"{target} was removed"
        return f"{target} is a later name of {node_id} — a link names the id, `{node_id}`"
    close = difflib.get_close_matches(target, ids, n=1)
    return f"{target} is not a node" + (f" — closest is `{close[0]}`" if close else "")


def _cycles(
    nodes: dict[str, Node],
    folders: dict[str, str],
    link_lines: dict[str, dict[tuple[str, str], int]],
) -> list[Problem]:
    """One message per tangle, with one whole ring: five messages about one tangle would hide the
    one wrong edge."""
    problems: list[Problem] = []
    for kind in ("needs", "goes-deeper"):
        graph = {
            node_id: [link.node for of, link in node.links if of == kind and link.node in nodes]
            for node_id, node in nodes.items()
        }
        for ring in rings(graph):
            start = ring.ids[0]
            if ring.ids == (start, start):
                continue  # a node linking to itself is refused per node (part 2)
            message = f"a cycle — {ring}"
            if ring.more > 0:
                noun, verb = ("node", "is") if ring.more == 1 else ("nodes", "are")
                message += f", and {ring.more} more {noun} {verb} caught in it"
            problems.append(
                Problem(
                    file=f"{folders[start]}/{NODE_FILE}",
                    field=kind,
                    line=link_lines.get(start, {}).get((kind, ring.ids[1])),
                    code="CS0504",
                    message=message,
                )
            )
    return problems
