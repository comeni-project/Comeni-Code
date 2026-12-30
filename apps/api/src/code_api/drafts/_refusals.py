"""What a draft step refuses, each a class with its code (N4)."""

from collections.abc import Sequence
from uuid import UUID

from code_api.accounts.services import User
from code_api.drafts.models import Draft, Revision
from code_api.errors import DomainError
from code_schema import Problem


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
        self.was = state  # the state it was in


class AlreadyOpen(DomainError):
    code = "CA0202"

    def __init__(self, held: Draft, contributors: list[User]) -> None:
        names = ", ".join(user.email for user in contributors) or "nobody"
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

    def __init__(self, node_id: str, *, removed: bool = False) -> None:
        super().__init__(
            f"{node_id} was removed, and its name is not used again."
            if removed
            else f"The index has no node {node_id}; open it as a new node instead."
        )


class CannotEdit(DomainError):
    """The edit does not apply to this node."""

    code, status = "CA0205", 422


class NotAllowed(DomainError):
    code, status = "CA0206", 403
    says = "Only someone who saved this draft, or an operator, may do this."


class AlreadyANode(DomainError):
    code = "CA0207"

    def __init__(self, name: str, node_id: str, *, removed: bool = False) -> None:
        if removed:
            said = f"{name} is a name of a node that was removed; pick another."
        elif name != node_id:
            said = f"{name} is a name of the node {node_id}; pick another."
        else:
            said = f"{name} is already a node; open a draft of it instead."
        super().__init__(said)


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


class MoveNotDone(RuntimeError):
    """A move left without `done`: a step's own mistake, never a learner's or an author's."""
