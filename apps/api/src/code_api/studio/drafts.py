"""Opening, saving and discarding drafts (M4.4 spec, M4W.1–M4W.3).

A save reads the latest revision's files into a `Node` with `code-schema`, applies a pure edit,
writes the files with the canonical writer and reads them back with the index's regions and
providers — the parse CI runs on the content repository. An error refuses the save and stores
nothing; a warning is stored with it. Each save names the revision it was based on, and a save on
a stale one is refused (optimistic concurrency, M4W.0).
"""

import hashlib
from collections.abc import Container, Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from django.db import IntegrityError, connection, transaction

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content import live
from code_api.content.index import INDEX_LOCK
from code_api.errors import DomainError, ItemOut, sentence
from code_api.studio.ai_origins import snapshot as origin_snapshot
from code_api.studio.log import record
from code_api.studio.models import LIVE_STATES, Asset, Draft, DraftEvent, Revision
from code_schema import Level, Node, NodeFiles, Problem, TextBlock, parse_node_files
from code_schema.advice import advice
from code_schema.edits import Edit, EditError, Unfaithful
from code_schema.exam import MIN_EXAM
from code_schema.files import NODE_FILE
from code_schema.graph import graph_problems
from code_schema.images import sniff
from code_schema.links import locate_links
from code_schema.question_rules import question_checks
from code_schema.writer import node_texts, write_node_yaml


class NoSuchDraft(DomainError):
    code, status = "CA0201", 404

    def __init__(self, public_id: UUID) -> None:
        super().__init__(f"No draft has the id {public_id}.")


class Discarded(DomainError):
    """A discarded draft is gone for every step (M4.4)."""

    code, status = "CA0201", 404
    says = "This draft was discarded."


class WrongState(DomainError):
    code = "CA0211"

    def __init__(self, state: str, needs: Sequence[str]) -> None:
        super().__init__(f"This draft is {state}; this step needs it {' or '.join(needs)}.")
        self.state = state


class AlreadyOpen(DomainError):
    code = "CA0202"

    def __init__(self, held: Draft) -> None:
        names = ", ".join(user.email for user in contributors(held)) or "nobody"
        super().__init__(
            f"{held.node_id} already has a draft ({held.state}), {held.public_id}, by {names}."
        )


class Stale(DomainError):
    """Someone saved since the revision this was based on (optimistic concurrency, M4W.0)."""

    code = "CA0203"

    def __init__(self, latest: Revision) -> None:
        who = "nobody" if latest.saved_by is None else latest.saved_by.email
        super().__init__(
            f"This draft is at revision {latest.number}, saved by {who}; reload it and try again."
        )
        self.latest = latest


class NotIndexed(DomainError):
    code, status = "CA0204", 404

    def __init__(self, node_id: str) -> None:
        super().__init__(f"The index has no node {node_id}; open it as a new node instead.")


class CannotEdit(DomainError):
    """The edit does not apply to this node."""

    code, status = "CA0205", 422


class NotAllowed(DomainError):
    code, status = "CA0206", 403
    says = "Only someone who saved this draft, or an operator, may do this."


class AlreadyANode(DomainError):
    code = "CA0207"

    def __init__(self, node_id: str) -> None:
        super().__init__(f"{node_id} is already a node; open a draft of it instead.")


class Refused(DomainError):
    """The files a save would make have errors; nothing was stored."""

    code, status = "CA0208", 422
    says = "The files would not validate."

    def __init__(self, problems: Sequence[Problem], detail: str = "") -> None:
        super().__init__(detail, problems=problems)


class Unreadable(Refused):
    """Files that were valid when they were stored, and are not against today's index (#173)."""

    says = (
        "These files no longer read against the index's registries; "
        "rebuild the index (manage.py rebuild_index), then try again."
    )


class Garbled(DomainError):
    """The edit's files read back as a different node: the save would not store what was sent."""

    code, status = "CA0210", 422
    says = (
        "The save's files would read back as something else than was sent: keep a title on one "
        "line, and keep ::: lines out of a block's text. Nothing was stored."
    )


def get(public_id: UUID) -> Draft:
    found = Draft.objects.filter(public_id=public_id).first()
    if found is None:
        raise NoSuchDraft(public_id)
    return found


def need(draft: Draft, *states: str) -> None:
    """The draft is in one of `states`, or the step is refused (#188)."""
    if draft.state == Draft.State.DISCARDED:
        raise Discarded()
    if draft.state not in states:
        raise WrongState(draft.state, states)


def need_contributor(draft: Draft, by: User) -> None:
    if not by.can_act_as(Role.OPERATOR) and by not in contributors(draft):
        raise NotAllowed()


@dataclass(frozen=True)
class Saved:
    revision: Revision
    warnings: list[Problem]


def read(node_id: str, folder: str, files: NodeFiles) -> tuple[Node | None, list[Problem]]:
    """The draft's files read as CI reads a node folder, against the index's registries."""
    return parse_node_files(
        files,
        node_id=node_id,
        regions=set(live.current().regions),
        providers=dict(live.current().providers),
        where=f"{folder}/",
    )


def images_of(revision: Revision) -> dict[str, bytes]:
    """The revision's image files by name, read from their assets (M6IM.3)."""
    if not revision.images:
        return {}
    found = {
        a.sha256: bytes(a.data) for a in Asset.objects.filter(sha256__in=revision.images.values())
    }
    return {name: found[sha] for name, sha in revision.images.items() if sha in found}


def _stored(images: Mapping[str, bytes]) -> dict[str, str]:
    """Each file kept once as an asset, by its sha256; the revision's mapping (M6IM.3)."""
    mapping: dict[str, str] = {}
    for name, data in images.items():
        sha = hashlib.sha256(data).hexdigest()
        Asset.objects.get_or_create(
            sha256=sha,
            defaults={
                "media_type": sniff(data) or "application/octet-stream",
                "size": len(data),
                "data": data,
            },
        )
        mapping[name] = sha
    return mapping


def latest(draft: Draft) -> Revision:
    return draft.revisions.order_by("-number").first()  # type: ignore[return-value]


def node_of(draft: Draft, revision: Revision | None = None) -> tuple[Node | None, list[Problem]]:
    """The node a revision holds (the latest by default), and its problems.

    A revision parsed when it was saved, but it is read against the index's registries as they
    are now: if a rebuild dropped a region or a licence it uses, the node is None and the problems
    say why, never a 500 (#173). Such a draft is discarded, or the registry is restored.
    """
    shown = revision or latest(draft)
    files = NodeFiles(shown.texts, images_of(shown))
    return read(draft.node_id, draft.folder, files)


def readable(draft: Draft, revision: Revision | None = None) -> Node:
    """`node_of` for a step that needs the node whole."""
    node, problems = node_of(draft, revision)
    if node is None:
        raise Unreadable(problems)
    return node


def contributors(draft: Draft) -> list[User]:
    """Everyone who saved a revision, in the order they first saved."""
    seen: dict[int, User] = {}
    for revision in draft.revisions.order_by("number").select_related("saved_by"):
        if revision.saved_by is not None and revision.saved_by.pk not in seen:
            seen[revision.saved_by.pk] = revision.saved_by
    return list(seen.values())


def _start(
    node: Node,
    folder: str,
    base_digest: str,
    by: User,
    change: str,
    images: Mapping[str, bytes] | None = None,
    refused: type[Refused] = Refused,
) -> Draft:
    files = NodeFiles(node_texts(node), images or {})
    _, problems = read(node.id, folder, files)
    if any(problem.refuses for problem in problems):
        raise refused(problems)
    try:
        with transaction.atomic():
            draft = Draft.objects.create(
                node_id=node.id, folder=folder, base_digest=base_digest, created_by=by
            )
            Revision.objects.create(
                draft=draft,
                number=1,
                texts=files.texts,
                images=_stored(images or {}),
                origins=origin_snapshot(node),
                saved_by=by,
                change=change,
            )
            record(draft, DraftEvent.Kind.OPENED, by=by, revision=1)
    except IntegrityError:
        # The partial unique constraint: another live draft of this node exists, or won a race.
        held = _open_draft(node.id)
        if held is None:
            raise  # some other integrity error: not ours to word
        raise AlreadyOpen(held) from None
    return draft


def _open_draft(node_id: str) -> Draft | None:
    return Draft.objects.filter(node_id=node_id, state__in=LIVE_STATES).first()


def open_existing(node_id: str, *, by: User) -> Draft:
    """A draft of an indexed node, from the index, at the latest applied build (M4W.2)."""
    if (held := _open_draft(node_id)) is not None:
        raise AlreadyOpen(held)
    with transaction.atomic():
        # The rebuild's lock, shared: no rebuild commits while the node, its folder and the build
        # are read, so the base version is the build the node came from (#173).
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock_shared(%s)", [INDEX_LOCK])
        index = live.current()
        node = index.nodes.get(node_id)
        if node is None:
            raise NotIndexed(node_id)
        images = live.image_files(node_id)
    folder = index.folders[node_id]
    return _start(node, folder, index.digest, by, "opened from the index", images, Unreadable)


def open_new(
    node_id: str,
    *,
    title: str,
    claim: str,
    region: str,
    level: Level,
    minutes: int,
    by: User,
) -> Draft:
    """A draft of a node the index does not have; its folder is its region's (M4W.2)."""
    if live.node(node_id) is not None:
        raise AlreadyANode(node_id)
    if (held := _open_draft(node_id)) is not None:
        raise AlreadyOpen(held)
    # The format refuses an empty body, so a new node's starts as its claim: valid from revision
    # 1, and the first thing an author rewrites.
    node = Node(
        id=node_id,
        title=title,
        claim=claim,
        region=region,
        level=level,
        minutes=minutes,
        blocks=(TextBlock(f"{claim}\n"),),
    )
    return _start(node, f"{region}/{node_id}", "", by, "opened as a new node")


def _edited(node: Node, edit: Edit) -> Node:
    """The edit applied, what `code-schema` refuses in it said as a refusal of the save."""
    try:
        edited = edit.run(node)
    except Unfaithful:
        raise Garbled() from None
    except EditError as wrong:
        if wrong.problems:
            raise Refused(wrong.problems, sentence(wrong)) from wrong
        raise CannotEdit(sentence(wrong)) from wrong
    return edited


@dataclass(frozen=True)
class Made:
    """What a save would store: the node, its files and their problems, none of which refuse."""

    node: Node
    files: NodeFiles
    held: dict[str, bytes]
    warnings: list[Problem]


def _made(
    draft: Draft, current: Revision, edit: Edit, images: Mapping[str, bytes] | None
) -> tuple[Node, Made]:
    """The edit applied to `current` and its files read back, as CI reads them; refused as a save
    is (Refused, CannotEdit, Garbled). The node before the edit comes too."""
    node = readable(draft, current)
    edited = _edited(node, edit)
    recorded = {record.file for record in edited.images}
    brought = {**images_of(current), **(images or {})}
    held = {name: data for name, data in brought.items() if name in recorded}
    files = NodeFiles(node_texts(edited), held)
    again, problems = read(draft.node_id, draft.folder, files)
    if any(problem.refuses for problem in problems):
        raise Refused(problems)
    if again != edited:
        # A title with a newline, a ::: line inside a callout: the files say something else
        # than the edit, so storing them would not be what was sent (#174).
        raise Garbled()
    return node, Made(edited, files, held, problems)


def _current(draft: Draft, based_on: int) -> Revision:
    need(draft, Draft.State.OPEN)
    current = latest(draft)
    if current.number != based_on:
        raise Stale(current)
    return current


def save(
    draft: Draft,
    *,
    based_on: int,
    edit: Edit,
    by: User,
    images: Mapping[str, bytes] | None = None,
) -> Saved:
    """One edit, one revision — or none, if the edit's files have errors or `based_on` is stale.
    `images` are the files the edit brings, by name (M6IM.3); a file no record names any more goes
    with its record, so removing an image needs no bytes (part 7 spec, E3). The change line is the
    edit's own.

    The draft row is locked for the save, so two saves on one draft run one after the other, and
    the second sees the first's revision.
    """
    with transaction.atomic():
        locked = Draft.objects.select_for_update().get(pk=draft.pk)
        current = _current(locked, based_on)
        _, made = _made(locked, current, edit, images)
        revision = Revision.objects.create(
            draft=locked,
            number=current.number + 1,
            texts=made.files.texts,
            images=_stored(made.held),
            origins=origin_snapshot(made.node),
            saved_by=by,
            change=edit.describe(),
        )
    return Saved(revision=revision, warnings=made.warnings)


@dataclass(frozen=True)
class Checked:
    """What a save would say (part 8 spec, K5): whether it would store the edit, the problems that
    would refuse it, its warnings, and the node before and as it would be."""

    saves: bool
    problems: list[Problem]
    warnings: list[Problem]
    before: Node
    after: Node | None


def check(
    draft: Draft,
    *,
    based_on: int,
    edit: Edit,
    images: Mapping[str, bytes] | None = None,
) -> Checked:
    """The save's path, storing nothing and locking nothing: a check while an author types. A stale
    revision refuses as a save does; problems in the files, an edit that cannot apply and files
    that would read back otherwise are the answer, not a refusal."""
    current = _current(draft, based_on)
    try:
        before, made = _made(draft, current, edit, images)
    except (CannotEdit, Garbled) as refusal:
        # An edit that cannot apply, or whose files would read back otherwise (a new figure's
        # empty caption), is the check's answer too: the composer still draws what reads.
        said = Problem(file=draft.folder, code=refusal.code, message=refusal.body().detail)
        return Checked(False, [said], [], readable(draft, current), None)
    except Refused as refused:
        found = list(refused.problems)
        before = readable(draft, current)
        return Checked(
            False,
            [p for p in found if p.refuses],
            [p for p in found if not p.refuses],
            before,
            None,
        )
    return Checked(True, [], made.warnings, before, made.node)


def discard(draft: Draft, *, by: User) -> Draft:
    """A contributor or an operator ends a draft; it and its revisions stay as history."""
    with transaction.atomic():
        locked = Draft.objects.select_for_update().get(pk=draft.pk)
        need(locked, Draft.State.OPEN)
        need_contributor(locked, by)
        locked.state = Draft.State.DISCARDED
        locked.save(update_fields=["state"])
        record(locked, DraftEvent.Kind.DISCARDED, by=by, revision=latest(locked).number)
    return locked


def verify(draft: Draft) -> list[Problem]:
    return _checked(draft)[1]


def _index_nodes() -> tuple[dict[str, Node], dict[str, str]]:
    """Every indexed node and its folder, of one build (#174)."""
    index = live.current()
    return dict(index.nodes), dict(index.folders)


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


def live_nodes() -> dict[str, tuple[Draft, Node]]:
    """Each live draft that reads, with its node, by its node's id (one per node, M4W.1). A draft
    that no longer reads is no link target: a link to it is a missing node, never also CA0224
    (#341)."""
    found: dict[str, tuple[Draft, Node]] = {}
    for draft in Draft.objects.filter(state__in=LIVE_STATES):
        node, _ = node_of(draft)  # its own problems are its own (M6LD.2)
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


def _checked(draft: Draft) -> tuple[Node | None, list[Problem]]:
    """The draft's node and the problems it carries or causes (M6LD.1–M6LD.2), with every live
    draft in place over the index. A problem shows when it is in the draft's folder, or when it is
    gone with the draft taken back out; a link to a draft not landed adds CA0224. It loads the
    whole index and runs the graph rules twice per call."""
    node, problems = node_of(draft)
    if node is None:
        return None, problems
    indexed, indexed_folders = _index_nodes()
    nodes, folders = dict(indexed), dict(indexed_folders)
    live = live_nodes()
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
    return node, sorted([*problems, *shown], key=Problem.sort_key)


@dataclass(frozen=True)
class Item:
    rule: str
    passed: bool
    detail: str

    @property
    def out(self) -> ItemOut:
        return ItemOut(rule=self.rule, passed=self.passed, detail=self.detail)


def checks(draft: Draft) -> tuple[list[Item], list[Problem], dict[str, list[Item]]]:
    """M4's bar before submitting (M4W.5) and the problems behind it, from one check (M4K.6): it
    verifies clean, a level, a resource, four exam questions; and each exam question's own checks,
    by its id in pool order (M4P.4)."""
    node, problems = _checked(draft)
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
    by_question = (
        {}
        if node is None
        else {
            question.id: [
                Item(check.says, check.passed, check.detail)
                for check in question_checks(question, problems)
            ]
            for question in node.exam
        }
    )
    return items, problems, by_question


def checklist(draft: Draft) -> list[Item]:
    """The checklist alone, as submitting and approving read it (M4.5)."""
    return checks(draft)[0]
