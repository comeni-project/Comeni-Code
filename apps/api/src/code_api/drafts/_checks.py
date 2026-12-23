"""A draft's checks: its problems with every live draft in place over the index (M6LD.1–M6LD.2),
and the checklist before submitting (M4W.5)."""

from collections.abc import Container
from dataclasses import dataclass
from functools import cached_property

from code_api.content import services as live
from code_api.drafts._reading import images_by, latest_of, node_of, read
from code_api.drafts.models import LIVE_STATES, Draft
from code_api.errors import ItemOut
from code_schema import Node, NodeFiles, Problem
from code_schema.advice import advice
from code_schema.exam import MIN_EXAM
from code_schema.files import NODE_FILE
from code_schema.graph import graph_problems
from code_schema.links import locate_links
from code_schema.question_rules import question_checks
from code_schema.writer import write_node_yaml


class Overlay:
    """The index and every live draft, as one request sees them: read once, shared by every draft
    a request checks (part 10 spec, A4)."""

    @cached_property
    def build(self) -> live.LiveIndex:
        """The live index, asked for once per request."""
        return live.current()

    @cached_property
    def index(self) -> tuple[dict[str, Node], dict[str, str]]:
        """Every indexed node and its folder, of one build (#174)."""
        return dict(self.build.nodes), dict(self.build.folders)

    @cached_property
    def live(self) -> dict[str, tuple[Draft, Node]]:
        return live_nodes(self.build)


def _index_nodes() -> tuple[dict[str, Node], dict[str, str]]:
    nodes, folders = Overlay().index
    return dict(nodes), dict(folders)


def link_lines(node: Node, folder: str) -> dict[tuple[str, str], int]:
    return locate_links(write_node_yaml(node), file=f"{folder}/{NODE_FILE}")


Lines = dict[str, dict[tuple[str, str], int]]


def _lines(nodes: dict[str, Node], folders: dict[str, str]) -> Lines:
    """Where each node's links are written: found by writing and reading every node.yaml."""
    return {node_id: link_lines(each, folders[node_id]) for node_id, each in nodes.items()}


def in_place(standing: list[Draft]) -> list[Problem]:
    """Every problem of `standing` together (M4W.5, M4L.3): `code-schema`'s graph rules, as
    `validate` runs them, with each draft's latest revision in place of its indexed node, against
    every other node in the index, plus each draft's own problems. A draft that no longer reads
    adds its problems and stays out of the graph. Landing's check: the index and the batch."""
    nodes, folders = _index_nodes()
    problems: list[Problem] = []
    for draft in standing:
        node, own = node_of(draft)
        problems.extend(own)
        if node is not None:
            nodes[draft.node_id], folders[draft.node_id] = node, draft.folder
    return sorted(
        [*problems, *graph_problems(nodes, folders, _lines(nodes, folders))], key=Problem.sort_key
    )


def live_nodes(build: live.LiveIndex | None = None) -> dict[str, tuple[Draft, Node]]:
    """Each live draft that reads, with its node, by its node's id (one per node, M4W.1). A draft
    that no longer reads is no link target: a link to it is a missing node, never also CA0224
    (#341)."""
    found: dict[str, tuple[Draft, Node]] = {}
    standing = list(Draft.objects.filter(state__in=LIVE_STATES))
    latest = latest_of(standing)
    images = images_by(latest.values())
    for draft in standing:
        revision = latest[draft.pk]
        files = NodeFiles(revision.texts, images[revision.pk])
        node, _ = read(draft.node_id, draft.folder, files, build)  # its own problems (M6LD.2)
        if node is not None:
            found[draft.node_id] = (draft, node)
    return found


def indexed_ids() -> set[str]:
    return set(live.current().nodes)


def unlanded_links(node: Node, indexed: set[str], live: Container[str]) -> list[tuple[str, str]]:
    """The node's links to a live draft (of `live`'s ids) of a node the index does not have
    (M6LD.1), as
    `(kind, target)` in link order: needs, goes-deeper, related."""
    return [
        (kind, link.node)
        for kind, link in node.links
        if link.node not in indexed and link.node in live and link.node != node.id
    ]


def _where(problem: Problem) -> tuple[str, str | None, int | None, str]:
    return problem.file, problem.field, problem.line, problem.code


def checked(
    draft: Draft, node: Node | None, problems: list[Problem], overlay: Overlay
) -> list[Problem]:
    """The draft's node and the problems it carries or causes (M6LD.1–M6LD.2), with every live
    draft in place over the index. A problem shows when it is in the draft's folder, or when it is
    gone with the draft taken back out; a link to a draft not landed adds CA0224. It runs the
    graph rules twice; the index and the live drafts are the overlay's, read once per request."""
    if node is None:
        return problems
    indexed, indexed_folders = overlay.index
    nodes, folders = dict(indexed), dict(indexed_folders)
    live = overlay.live
    for node_id, (other, placed) in live.items():
        if other.pk != draft.pk:
            nodes[node_id], folders[node_id] = placed, other.folder
    without_nodes, without_folders = dict(nodes), dict(folders)
    if draft.node_id in indexed:
        without_nodes[draft.node_id] = indexed[draft.node_id]
        without_folders[draft.node_id] = indexed_folders[draft.node_id]
    else:
        without_nodes.pop(draft.node_id, None)
        without_folders.pop(draft.node_id, None)
    nodes[draft.node_id], folders[draft.node_id] = node, draft.folder
    lines = _lines(nodes, folders)  # the runs differ in this node alone
    without_lines = {
        **lines,
        **_lines({i: n for i, n in without_nodes.items() if i == draft.node_id}, without_folders),
    }
    # Compared without their message: a missing node's "closest is" may name this draft's node, and
    # rewording another draft's problem does not make it this draft's (#340).
    without = {_where(p) for p in graph_problems(without_nodes, without_folders, without_lines)}
    own = f"{draft.folder}/"
    shown = [
        p
        for p in graph_problems(nodes, folders, lines)
        if p.file.startswith(own) or _where(p) not in without
    ]
    shown += [
        Problem(
            file=f"{draft.folder}/{NODE_FILE}",
            field=kind,
            line=lines[draft.node_id].get((kind, target)),
            code="CA0224",
            message=f"{kind.replace('-', ' ')} {target}, a draft that has not landed",
        )
        for kind, target in unlanded_links(node, set(indexed), live)
    ]
    # Advice on what a learner gets, never an error (M8.2 D6).
    shown += advice(node, where=own)
    return sorted([*problems, *shown], key=Problem.sort_key)


@dataclass(frozen=True)
class Item:
    rule: str
    passed: bool
    detail: str

    @property
    def out(self) -> ItemOut:
        return ItemOut(rule=self.rule, passed=self.passed, detail=self.detail)


def checklist_of(node: Node | None, problems: list[Problem]) -> list[Item]:
    """M4's bar before submitting (M4W.5), from one check (M4K.6): it verifies clean, a level, a
    resource, four exam questions."""
    errors = [problem for problem in problems if problem.refuses]
    resources = 0 if node is None else len(node.resources)
    exam = 0 if node is None else len(node.exam)
    items = [
        Item(
            "verifies clean",
            not errors,
            "no problems" if not errors else f"{len(errors)} problem(s); see verify",
        ),
        Item("a level", node is not None, "" if node is None else f"{node.level.value}"),
        Item("a resource", resources >= 1, f"{resources} resource(s)"),
        Item("four exam questions", exam >= MIN_EXAM, f"{exam} of {MIN_EXAM}"),
    ]
    return items


def by_question_of(node: Node | None, problems: list[Problem]) -> dict[str, list[Item]]:
    """Each exam question's own checks, by its id in pool order (M4P.4)."""
    if node is None:
        return {}
    return {
        question.id: [
            Item(check.says, check.passed, check.detail)
            for check in question_checks(question, problems)
        ]
        for question in node.exam
    }
