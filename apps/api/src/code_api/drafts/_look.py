"""One draft, as one request sees it (part 10 spec, A4): each thing worked out on first use and
kept, so a page, a check or a move asks for none of it twice."""

from collections.abc import Iterable, Sequence
from functools import cached_property

from code_api.accounts.services import Role, User
from code_api.drafts._checks import (
    Item,
    Overlay,
    _index_nodes,
    _lines,
    by_question_of,
    checked,
    checklist_of,
)
from code_api.drafts._reading import node_of
from code_api.drafts._refusals import NotAllowed
from code_api.drafts.models import Draft, Revision
from code_schema import Node, Problem
from code_schema.graph import graph_problems


class Look:
    def __init__(
        self,
        draft: Draft,
        overlay: Overlay | None = None,
        revisions: list[Revision] | None = None,
    ) -> None:
        self.draft = draft
        self.overlay = overlay or Overlay()
        self._revisions = revisions

    @cached_property
    def saves(self) -> list[Revision]:
        """Every revision, oldest first: given by `looks`, or read here in one query."""
        if self._revisions is not None:
            return self._revisions
        return list(self.draft.revisions.order_by("number").select_related("saved_by"))

    @property
    def revision(self) -> Revision:
        return self.saves[-1]

    @cached_property
    def number(self) -> int:
        """The latest revision's number: from the history when it is read, else one small query
        (a move logs it, and may need nothing else of the history)."""
        if self._revisions is not None or "saves" in self.__dict__:
            return self.revision.number
        return self.draft.revisions.order_by("-number").values_list("number", flat=True)[0]

    def at(self, number: int) -> Revision:
        """The revision of that number."""
        return next(revision for revision in self.saves if revision.number == number)

    @cached_property
    def read(self) -> tuple[Node | None, list[Problem]]:
        """The latest revision's node and its own problems, read against today's registries."""
        return node_of(self.draft, self.revision, self.overlay.build)

    def node_at(self, number: int) -> Node | None:
        """The node an earlier revision held, read against the same build."""
        return node_of(self.draft, self.at(number), self.overlay.build)[0]

    @property
    def node(self) -> Node | None:
        return self.read[0]

    @cached_property
    def contributors(self) -> list[User]:
        """Everyone who saved a revision, in the order they first saved."""
        seen: dict[int, User] = {}
        for revision in self.saves:
            if revision.saved_by is not None and revision.saved_by.pk not in seen:
                seen[revision.saved_by.pk] = revision.saved_by
        return list(seen.values())

    @cached_property
    def problems(self) -> list[Problem]:
        """What it carries or causes, every live draft in place over the index (M6LD.1–M6LD.2)."""
        node, own = self.read
        return checked(self.draft, node, own, self.overlay)

    @cached_property
    def checklist(self) -> list[Item]:
        return checklist_of(self.node, self.problems)

    @cached_property
    def by_question(self) -> dict[str, list[Item]]:
        return by_question_of(self.node, self.problems)


def contributors(draft: Draft) -> list[User]:
    """Everyone who saved a revision of `draft`, in the order they first saved."""
    return Look(draft).contributors


def looks(drafts: Iterable[Draft]) -> dict[Draft, Look]:
    """A look at each draft, sharing one view of the index and the live drafts, their revisions
    read in one query for all."""
    held = list(drafts)
    overlay = Overlay()
    by_draft: dict[int, list[Revision]] = {draft.pk: [] for draft in held}
    for revision in (
        Revision.objects.filter(draft__in=held).order_by("number").select_related("saved_by")
    ):
        by_draft[revision.draft_id].append(revision)
    return {draft: Look(draft, overlay, by_draft[draft.pk]) for draft in held}


def need_contributor(draft: Draft, by: User) -> None:
    if not by.can_act_as(Role.OPERATOR) and by not in contributors(draft):
        raise NotAllowed()


def in_place(standing: Sequence[Look]) -> list[Problem]:
    """Every problem of `standing` together (M4W.5, M4L.3): `code-schema`'s graph rules, as
    `validate` runs them, with each draft's latest revision in place of its indexed node, against
    every other node in the index, plus each draft's own problems. A draft that no longer reads
    adds its problems and stays out of the graph. Landing's check: the index and the batch."""
    nodes, folders = _index_nodes()
    problems: list[Problem] = []
    for look in standing:
        node, own = look.read
        draft = look.draft
        problems.extend(own)
        if node is not None:
            nodes[draft.node_id], folders[draft.node_id] = node, draft.folder
    return sorted(
        [*problems, *graph_problems(nodes, folders, _lines(nodes, folders))], key=Problem.sort_key
    )
