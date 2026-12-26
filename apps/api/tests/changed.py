"""A test's own edit: a function of the node, saved as one revision.

Studio's edits are the classes in `code_schema.edits`; a test sometimes needs a node changed in a
way no single edit makes (several at once, a figure placed by hand, nothing beside new image bytes).
`Changed` is that change, as an `Edit`, so it takes the save's one path. Not a kind a request
sends.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from code_schema import Node
from code_schema.edits import Edit
from code_schema.provenance import Labels


@dataclass(frozen=True)
class Changed(Edit, sent=False):
    change: Callable[[Node], Node]
    said: str = "a test's change"
    kind: str = field(default="changed", init=False)

    def apply(self, node: Node) -> Node:
        return self.change(node)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        # Each block keeps its place's labels, as far as both have places; a new one has none.
        held = [ids for _, ids in labels]
        return [(b, held[at] if at < len(held) else []) for at, b in enumerate(after.blocks)]

    def describe(self) -> str:
        return self.said


@dataclass(frozen=True)
class Both(Edit, sent=False):
    """Several edits, one after another, as one save: each carries its own origins."""

    edits: tuple[Edit, ...]
    kind: str = field(default="both", init=False)

    def apply(self, node: Node) -> Node:
        for each in self.edits:
            node = each.run(node)
        return node

    def run(self, node: Node) -> Node:
        return self.apply(node)

    def describe(self) -> str:
        return "; ".join(each.describe() for each in self.edits)


def both(*edits: Edit) -> Both:
    return Both(edits)


NOTHING = Changed(lambda node: node, "nothing")
