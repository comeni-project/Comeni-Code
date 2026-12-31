"""Members, their roles and what is theirs (M4.3, M8.2 D4; part 10 spec, A3). Other apps use only
the names in `__all__`."""

from enum import StrEnum
from uuid import UUID

from code_api.accounts._personal import Personal, personal
from code_api.accounts.access import RoleTooLow, active, hold
from code_api.accounts.account import anonymise, export, prune_unverified
from code_api.accounts.models import User
from code_api.accounts.people import deactivate_from_the_server
from code_api.accounts.restored import Since, delete_again, learners, named, since, team
from code_api.accounts.roles import Role, can_act_as
from code_api.sorting import by_name

__all__ = [
    "Judging",
    "Personal",
    "Role",
    "RoleTooLow",
    "User",
    "Since",
    "delete_again",
    "learners",
    "named",
    "since",
    "team",
    "active",
    "anonymise",
    "export",
    "prune_unverified",
    "active_member",
    "active_members",
    "can_act_as",
    "deactivate_from_the_server",
    "hold",
    "judging",
    "personal",
]


class Judging(StrEnum):
    """Whether someone may judge a piece of work (invariant 5): another's work; their own, which
    only an operator may judge, with a stated reason; or not at all, and why."""

    OTHER = "other"
    OWN = "own"
    TOO_LOW = "too-low"  # below a reviewer
    WROTE_IT = "wrote-it"  # their own work, and not an operator

    @property
    def allowed(self) -> bool:
        return self in (Judging.OTHER, Judging.OWN)

    @property
    def needs_reason(self) -> bool:
        return self is Judging.OWN


def judging(by: User, *, wrote: bool) -> Judging:
    """The one rule for who may approve what (invariant 5); each caller says no in its own words."""
    if not by.can_act_as(Role.REVIEWER):
        return Judging.TOO_LOW
    if not wrote:
        return Judging.OTHER
    return Judging.OWN if by.can_act_as(Role.OPERATOR) else Judging.WROTE_IT


def active_member(public_id: UUID) -> User | None:
    """The active member with that public id, or None."""
    return User.objects.filter(public_id=public_id, is_active=True).first()


def active_members() -> list[User]:
    """Every active member, by name."""
    return list(User.objects.filter(is_active=True).order_by(by_name(), "pk"))
