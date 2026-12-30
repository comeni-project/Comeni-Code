"""One draft, as one request sees it (part 10 spec, A4): each thing worked out on first use and
kept, so a page, a check or a move asks for none of it twice."""

from collections.abc import Iterable, Sequence
from functools import cached_property

from code_api.accounts.services import Role, User
from code_api.content import services as live
from code_api.drafts._checks import (
    Item,
    Overlay,
    _lines,
    by_question_of,
    checked,
    checklist_of,
)
from code_api.drafts._reading import folder_of, node_of
from code_api.drafts._refusals import NotAllowed
from code_api.drafts.models import Draft, Revision
from code_schema import Node, Problem
from code_schema.graph import graph_problems


class Look:
    def __init__(
        self,
        draft: Draft,
        overlay: Overlay | None = None,
        latest: Revision | None = None,
        savers: list[User] | None = None,
    ) -> None:
        self.draft = draft
        self.overlay = overlay or Overlay()
        self._latest = latest
        self._savers = savers
        self._at: dict[int, Revision] = {}

    @cached_property
    def revision(self) -> Revision:
        """The latest revision, read alone: given by `looks`, or one query here."""
        if self._latest is not None:
            return self._latest
        latest = self.draft.revisions.order_by("-number").select_related("saved_by").first()
        assert latest is not None  # a draft opens with its first revision
        return latest

    @property
    def folder(self) -> str:
        """Where its node is now, or for a new one was opened."""
        return folder_of(self.draft, self.overlay.build)

    @cached_property
    def number(self) -> int:
        """The latest revision's number: from it when it is read, else one small query (a move
        logs it, and may need nothing else)."""
        if self._latest is not None or "revision" in self.__dict__:
            return self.revision.number
        return self.draft.revisions.order_by("-number").values_list("number", flat=True)[0]

    def having(self, *numbers: int) -> Look:
        """The revisions of those numbers read now, in one query, for `at` to give."""
        wanted = [n for n in numbers if n not in self._at]
        for revision in self.draft.revisions.filter(number__in=wanted).select_related("saved_by"):
            self._at[revision.number] = revision
        return self

    def at(self, number: int) -> Revision:
        """The revision of that number, read once."""
        if self._latest is not None and self._latest.number == number:
            return self._latest
        if number not in self._at:
            self._at[number] = self.draft.revisions.select_related("saved_by").get(number=number)
        return self._at[number]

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
        if self._savers is not None:
            return self._savers
        return _savers([self.draft])[self.draft.pk]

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


def _savers(drafts: Sequence[Draft]) -> dict[int, list[User]]:
    """Who saved each draft, in the order they first saved: its revisions' savers alone, never
    their files."""
    found: dict[int, dict[int, User]] = {draft.pk: {} for draft in drafts}
    saves = (
        Revision.objects.filter(draft__in=drafts, saved_by__isnull=False)
        .only("draft_id", "number", "saved_by")
        .select_related("saved_by")
        .order_by("draft_id", "number")
    )
    for save in saves:
        assert save.saved_by is not None
        found[save.draft_id].setdefault(save.saved_by.pk, save.saved_by)
    return {draft: list(users.values()) for draft, users in found.items()}


def looks(drafts: Iterable[Draft], *, at: Sequence[int] = ()) -> dict[Draft, Look]:
    """A look at each draft, sharing one view of the index and the live drafts: each draft's
    latest revision read in one query for all, and its savers in another; with `at`, the revisions
    of those numbers in one more, for `Look.at` (landing's first revision)."""
    held = list(drafts)
    overlay = Overlay()
    latest = {
        revision.draft_id: revision
        for revision in Revision.objects.filter(draft__in=held)
        .order_by("draft_id", "-number")
        .distinct("draft_id")
        .select_related("saved_by")
    }
    savers = _savers(held)
    made = {draft: Look(draft, overlay, latest[draft.pk], savers[draft.pk]) for draft in held}
    if at:
        by_pk = {draft.pk: made[draft] for draft in held}
        numbered = Revision.objects.filter(draft__in=held, number__in=at).select_related("saved_by")
        for revision in numbered:
            by_pk[revision.draft_id]._at[revision.number] = revision  # noqa: SLF001 — its own
    return made


def need_contributor(draft: Draft, by: User) -> None:
    if not by.can_act_as(Role.OPERATOR) and by not in contributors(draft):
        raise NotAllowed()


def in_place(standing: Sequence[Look]) -> list[Problem]:
    """Every problem of `standing` together (M4W.5, M4L.3): `code-schema`'s graph rules, as
    `validate` runs them, with each draft's latest revision in place of its indexed node, against
    every other node in the index, plus each draft's own problems. A draft that no longer reads
    adds its problems and stays out of the graph. Landing's check: the index and the batch."""
    index = live.current()
    nodes, folders = dict(index.nodes), dict(index.folders)
    problems: list[Problem] = []
    for look in standing:
        node, own = look.read
        draft = look.draft
        problems.extend(own)
        if node is not None:
            nodes[draft.node_id], folders[draft.node_id] = node, look.folder
    return sorted(
        [*problems, *graph_problems(nodes, folders, _lines(nodes, folders), index.names)],
        key=Problem.sort_key,
    )
