"""One draft, as one request sees it (part 10 spec, A4): each thing worked out on first use and
kept, so a page, a check or a move asks for none of it twice."""

from collections.abc import Iterable
from functools import cached_property

from code_api.accounts.services import User
from code_api.drafts._checks import Item, Overlay, by_question_of, checked, checklist_of
from code_api.drafts._reading import images_of, read
from code_api.drafts.models import Draft, Revision
from code_schema import Node, NodeFiles, Problem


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

    def at(self, number: int) -> Revision:
        """The revision of that number."""
        return next(revision for revision in self.saves if revision.number == number)

    @cached_property
    def read(self) -> tuple[Node | None, list[Problem]]:
        """The latest revision's node and its own problems, read against today's registries."""
        shown = self.revision
        files = NodeFiles(shown.texts, images_of(shown))
        return read(self.draft.node_id, self.draft.folder, files, self.overlay.build)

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
