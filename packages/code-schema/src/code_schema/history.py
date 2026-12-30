"""A change to the content, compared with what was there before (self-hosting part 3, I4).

Everything stored about a node names it by its id, here and in installs nobody can reach, so an id
never disappears without a word and a name is never taken off the list. The caller gives both
versions as folders: this package runs no git.
"""

from __future__ import annotations

from code_schema.content import Content
from code_schema.names import REGISTRY
from code_schema.problems import Problem


def _known(content: Content) -> set[str]:
    """Every id the content accounts for: a node there now, one removed, or one renamed whose
    folder is missing, which `read_content` says."""
    return {*content.folders, *content.names.removed, *content.names.renamed}


def history_problems(before: Content, after: Content) -> list[Problem]:
    if not after.names_read:
        return []  # its own problem says so, and every id would look gone
    if not before.names_read:
        # Refusing the change that mends it would leave it broken for good.
        said = "the file could not be read before this change, so nothing was compared"
        return [Problem(file=REGISTRY, code="CS0710", message=said)]
    problems = []
    gone = sorted(_known(before) - _known(after))
    new = sorted(_known(after) - _known(before))
    for node_id in gone:
        said = (
            "list it under `removed`, or, if it was renamed, its new name under `renamed`"
            if len(new) != 1
            else f"if {new[0]} is it renamed, add `{node_id}: [{new[0]}]` under `renamed`; "
            "else list it under `removed`"
        )
        problems.append(
            Problem(file=REGISTRY, code="CS0709", message=f"{node_id} is gone — {said}")
        )
    for node_id, names in before.names.renamed.items():
        now = after.names.renamed.get(node_id, ())
        if now[: len(names)] != names:
            kept = ", ".join(names)
            problems.append(
                Problem(
                    file=REGISTRY,
                    field=node_id,
                    code="CS0616",
                    message=f"its names were [{kept}]; add new ones after them, and take none off",
                )
            )
    return problems
