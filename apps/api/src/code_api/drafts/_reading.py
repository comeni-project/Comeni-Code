"""Reading a draft: its revisions, its files as a node, who wrote it."""

from collections.abc import Iterable
from uuid import UUID

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content import live
from code_api.drafts._refusals import Discarded, NoSuchDraft, NotAllowed, Unreadable, WrongState
from code_api.drafts.models import Asset, Draft, Revision
from code_schema import Node, NodeFiles, Problem, parse_node_files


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


def read(
    node_id: str, folder: str, files: NodeFiles, build: live.LiveIndex | None = None
) -> tuple[Node | None, list[Problem]]:
    """The draft's files read as CI reads a node folder, against the index's registries: those of
    `build`, a request's view of the index, or the live one now."""
    index = build or live.current()
    return parse_node_files(
        files,
        node_id=node_id,
        regions=set(index.regions),
        providers=dict(index.providers),
        where=f"{folder}/",
    )


def latest_of(drafts: Iterable[Draft]) -> dict[int, Revision]:
    """Each draft's latest revision, by the draft's key, in one query."""
    keys = [draft.pk for draft in drafts]
    found = Revision.objects.filter(draft__in=keys).order_by("draft", "-number").distinct("draft")
    return {revision.draft_id: revision for revision in found}


def images_by(revisions: Iterable[Revision]) -> dict[int, dict[str, bytes]]:
    """Each revision's image files by name, by the revision's key, in one query (M6IM.3)."""
    held = list(revisions)
    shas = {sha for revision in held for sha in (revision.images or {}).values()}
    data = {a.sha256: bytes(a.data) for a in Asset.objects.filter(sha256__in=shas)} if shas else {}
    return {
        revision.pk: {n: data[sha] for n, sha in (revision.images or {}).items() if sha in data}
        for revision in held
    }


def images_of(revision: Revision) -> dict[str, bytes]:
    """The revision's image files by name, read from their assets (M6IM.3)."""
    if not revision.images:
        return {}
    found = {
        a.sha256: bytes(a.data) for a in Asset.objects.filter(sha256__in=revision.images.values())
    }
    return {name: found[sha] for name, sha in revision.images.items() if sha in found}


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
