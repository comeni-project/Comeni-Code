"""What the API sends of a member (M4A.1)."""

from __future__ import annotations

from uuid import UUID

from ninja import Schema

from code_api.accounts.models import User

__all__ = ["MemberOut"]


class MemberOut(Schema):
    """A member, named by public id; the integer key never leaves the database (M4A.1)."""

    public_id: UUID
    email: str
    name: str
    role: str

    @staticmethod
    def of(user: User) -> MemberOut:
        return MemberOut(public_id=user.public_id, email=user.email, name=user.name, role=user.role)
