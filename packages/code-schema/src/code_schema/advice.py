"""Advice on a node that parsed: what a person should still write (M8.2 D6).

Reading checks the format; advice is about what a learner gets. It is never an error, so a node
may land without it, and it is given only where a person reads warnings: `code-schema validate`
and Studio's verify.
"""

from code_schema.files import NODE_FILE
from code_schema.node import Node
from code_schema.problems import Problem


def advice(node: Node, *, where: str) -> list[Problem]:
    """The warnings for `node`, whose folder is `where` (ending in a slash)."""
    if node.questions:
        return []
    # Learners can then mark it known only on their own word (M8.2 D2).
    return [
        Problem(
            file=f"{where}{NODE_FILE}",
            line=1,
            code="CS0340",
            message="the node has no try questions — learners can mark it known only "
            "on their own word",
        )
    ]
