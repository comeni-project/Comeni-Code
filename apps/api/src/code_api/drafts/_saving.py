"""Opening, saving and discarding drafts (M4.4 spec, M4W.1–M4W.3).

A save reads the latest revision's files into a `Node` with `code-schema`, applies a pure edit,
writes the files with the canonical writer and reads them back with the index's regions and
providers — the parse CI runs on the content repository. An error refuses the save and stores
nothing; a warning is stored with it. Each save names the revision it was based on, and a save on
a stale one is refused (optimistic concurrency, M4W.0).
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass

from django.db import IntegrityError, connection, transaction

from code_api.accounts.services import User
from code_api.content import services as live
from code_api.content.services import INDEX_LOCK
from code_api.drafts._look import contributors, need_contributor
from code_api.drafts._moves import moving, opened
from code_api.drafts._origins import snapshot as origin_snapshot
from code_api.drafts._reading import (
    folder_of,
    images_of,
    latest,
    need,
    read,
    readable,
)
from code_api.drafts._refusals import (
    AlreadyANode,
    AlreadyOpen,
    CannotEdit,
    Garbled,
    NotIndexed,
    Refused,
    Stale,
    Unreadable,
)
from code_api.drafts.models import LIVE_STATES, Asset, Draft, Revision
from code_api.errors import sentence
from code_schema import Node, NodeFiles, Problem, TextBlock
from code_schema.edits import Edit, EditError, Unfaithful
from code_schema.images import sniff
from code_schema.node import CORE_FIELDS, NodeFields
from code_schema.writer import node_texts


@dataclass(frozen=True)
class Saved:
    revision: Revision
    warnings: list[Problem]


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
                node_id=node.id, opened_in=folder, base_digest=base_digest, created_by=by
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
            opened(draft, by=by)
    except IntegrityError:
        # The partial unique constraint: another live draft of this node exists, or won a race.
        held = _open_draft(node.id)
        if held is None:
            raise  # some other integrity error: not ours to word
        raise AlreadyOpen(held, contributors(held)) from None
    return draft


def _open_draft(node_id: str) -> Draft | None:
    return Draft.objects.filter(node_id=node_id, state__in=LIVE_STATES).first()


def open_existing(node_id: str, *, by: User) -> Draft:
    """A draft of an indexed node, from the index, at the latest applied build (M4W.2). An index
    of an earlier format is not read: it lacks what the draft keeps of its node."""
    live.require_built()
    node_id = live.current().id_of(node_id)
    if (held := _open_draft(node_id)) is not None:
        raise AlreadyOpen(held, contributors(held))
    with transaction.atomic():
        # The rebuild's lock, shared: no rebuild commits while the node, its folder and the build
        # are read, so the base version is the digest of the files it came from (#173).
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock_shared(%s)", [INDEX_LOCK])
        index = live.current()
        node = index.nodes.get(node_id)
        if node is None:
            raise NotIndexed(node_id, removed=node_id in index.names)
        images = live.image_files(node_id)
    folder = index.folders[node_id]
    return _start(
        node, folder, index.digests[node_id], by, "opened from the index", images, Unreadable
    )


def open_new(node_id: str, fields: NodeFields, *, by: User) -> Draft:
    """A draft of a node the index does not have; its folder is its region's (M4W.2)."""
    index = live.current()
    if index.taken(node_id):
        of = index.id_of(node_id)
        raise AlreadyANode(node_id, of, removed=of not in index.nodes)
    if (held := _open_draft(node_id)) is not None:
        raise AlreadyOpen(held, contributors(held))
    # The format refuses an empty body, so a new node's starts as its claim: valid from revision
    # 1, and the first thing an author rewrites.
    own = {name: getattr(fields, name) for name in CORE_FIELDS}  # a Node passed in, too
    node = Node(id=node_id, **own, blocks=(TextBlock(f"{fields.claim}\n"),))
    return _start(node, f"{fields.region}/{node_id}", "", by, "opened as a new node")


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
    again, problems = read(draft.node_id, folder_of(draft), files)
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
        said = Problem(file=folder_of(draft), code=refusal.code, message=refusal.body().detail)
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
    with moving(draft, "discard") as move:
        need_contributor(move.draft, by)
        move.done(by=by)
    return move.draft
