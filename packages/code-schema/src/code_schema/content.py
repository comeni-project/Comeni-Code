"""A whole content folder: its nodes, its regions, and the rules between nodes (spec M1P3.3).

`read_content` is what the validate command runs and what the index loader (part 5) will call,
so the two can never disagree about what a valid node is. It walks the filesystem, not git: the
pure package cannot run git, and in CI the checkout is exactly the tracked files.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path

from code_schema.files import BODY_FILE, NODE_FILE
from code_schema.graph import graph_problems
from code_schema.links import locate_links
from code_schema.names import REGISTRY as NAME_REGISTRY
from code_schema.names import Names, line_in, read_names
from code_schema.node import Node, read_node_files
from code_schema.problems import Problem
from code_schema.providers import REGISTRY as PROVIDER_REGISTRY
from code_schema.providers import Provider, read_providers
from code_schema.regions import Region, read_regions


@dataclass(frozen=True)
class Content:
    """Every node that parsed, every node folder found (parsed or not) and its files' digest, by
    the node's id; the registries and the problems."""

    nodes: dict[str, Node]
    folders: dict[str, str]
    regions: dict[str, Region]
    problems: tuple[Problem, ...]
    providers: dict[str, Provider]
    names: Names
    digests: dict[str, str]
    names_read: bool = True  # else `names` is empty for want of a names.yaml that reads

    @property
    def errors(self) -> tuple[Problem, ...]:
        """The problems that refuse; the rest are warnings, printed but never blocking (M4E.4)."""
        return tuple(problem for problem in self.problems if problem.refuses)

    def node_file(self, node_id: str) -> str:
        return f"{self.folders[node_id]}/{NODE_FILE}"


def _hidden(path: Path, root: Path) -> bool:
    return any(part.startswith(".") for part in path.relative_to(root).parts)


def _near_misses(root: Path, node_folders: list[Path]) -> list[Problem]:
    """Folders that look like a node but are not read as one — otherwise they fail silently."""
    problems: list[Problem] = []
    for folder in sorted([root, *(path for path in root.rglob("*") if path.is_dir())]):
        if _hidden(folder, root) or (folder / NODE_FILE).is_file():
            continue
        if any(node in folder.parents for node in node_folders):
            continue  # inside a node, such as its data/ folder
        where = "./" if folder == root else f"{folder.relative_to(root).as_posix()}/"
        names = sorted(path.name for path in folder.iterdir() if path.is_file())
        if BODY_FILE in names and folder != root:
            problems.append(
                Problem(
                    file=where,
                    code="CS0702",
                    message=f"has {BODY_FILE} but no {NODE_FILE} — a node folder holds both",
                )
            )
        for name in names:
            if difflib.get_close_matches(name, [NODE_FILE], n=1, cutoff=0.8):
                problems.append(
                    Problem(
                        file=where,
                        code="CS0703",
                        message=f"{name} is not read — did you mean {NODE_FILE}?",
                    )
                )
    return problems


def _taken(name: str, names: Names, folders: set[str]) -> str | None:
    """Why a folder may not have this name: another node had it, or this one has another now."""
    if name not in names.owners:
        return None
    node_id = names.id_of(name)
    if node_id in names.removed:
        of = f"the name of {node_id}" if name == node_id else f"a name of {node_id}"
        return f"{of}, which was removed"
    now = names.current(node_id)
    # With no folder of its current name, CS0615 says what is wrong, once.
    return f"a name of {node_id}, now {now}" if name != now and now in folders else None


def read_content(root: Path) -> Content:
    """Every node under `root`, the regions, and every problem, sorted. Never raises."""
    regions, problems = read_regions(root)
    # None means there is no registry, which only a resource makes a problem (M3P1.2).
    providers, provider_problems = read_providers(root)
    problems += provider_problems
    names, name_problems = read_names(root)
    problems += name_problems
    if (root / NODE_FILE).is_file():
        problems.append(
            Problem(
                file=NODE_FILE,
                code="CS0704",
                message="the content root is not a node — node folders go inside it",
            )
        )

    node_folders = sorted(
        path.parent
        for path in root.rglob(NODE_FILE)
        if path.parent != root and not _hidden(path.parent, root)
    )
    problems += _near_misses(root, node_folders)

    called = {folder.name for folder in node_folders}
    problems += [
        Problem(
            file=NAME_REGISTRY,
            field=node_id,
            line=line_in(root, node_id),
            code="CS0615",
            message=f"no folder is named {names.current(node_id)}",
        )
        for node_id in names.renamed
        if node_id not in names.removed and names.current(node_id) not in called
    ]

    nodes: dict[str, Node] = {}
    digests: dict[str, str] = {}
    folders: dict[str, str] = {}
    link_lines: dict[str, dict[tuple[str, str], int]] = {}
    for folder in node_folders:
        relative = folder.relative_to(root).as_posix()
        node_id = names.id_of(folder.name)
        if (why := _taken(folder.name, names, called)) is not None:
            said = f"{folder.name} is {why} — pick another name"
            problems.append(Problem(file=f"{relative}/", code="CS0708", message=said))
            continue
        if node_id in folders:
            # Sorted path order, so the same folder keeps the id on every run.
            problems.append(
                Problem(
                    file=f"{relative}/",
                    code="CS0705",
                    message=(
                        f"{folder.name} is already a node at {folders[node_id]}/ "
                        "— ids are unique across the tree"
                    ),
                )
            )
            continue
        folders[node_id] = relative
        node, node_problems, files = read_node_files(
            folder, node_id=node_id, regions=regions, root=root, providers=providers
        )
        problems += node_problems
        if files is not None:
            digests[node_id] = files.digest
        if node is not None and files is not None:
            nodes[node.id] = node
            text = files.texts[NODE_FILE]
            link_lines[node.id] = locate_links(text, file=f"{relative}/{NODE_FILE}")

    if not name_problems:  # else a renamed node looks new, and every link to it broken
        problems += graph_problems(nodes, folders, link_lines, names.owners)
    if providers is None:
        citing = sorted(node.id for node in nodes.values() if node.resources)
        if citing:
            problems.append(
                Problem(
                    file=PROVIDER_REGISTRY,
                    code="CS0612",
                    message=(
                        f"the file is missing, and {folders[citing[0]]}/{NODE_FILE} "
                        "cites a provider"
                    ),
                )
            )
    return Content(
        nodes=nodes,
        folders=folders,
        regions=regions,
        problems=tuple(sorted(problems, key=Problem.sort_key)),
        providers={} if providers is None else providers,
        names=names,
        digests=digests,
        names_read=not name_problems,
    )
