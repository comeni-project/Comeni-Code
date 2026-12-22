"""Members and their roles (M4.3; part 10 spec, A3). Other apps use only the names in `__all__`."""

from enum import StrEnum

from code_api.accounts.models import User
from code_api.accounts.roles import Role

__all__ = ["Judging", "judging"]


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
