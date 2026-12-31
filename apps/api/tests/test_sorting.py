"""Names are listed as people expect, whatever order the database has (self-hosting part 9, U7)."""

import pytest

from code_api.accounts.models import User
from code_api.accounts.services import active_members

pytestmark = pytest.mark.django_db


def test_accents_and_capitals_stand_where_they_are_looked_for() -> None:
    names = ["Zoe", "émile", "Frida", "Ángel", "bruno"]
    for number, name in enumerate(names):
        User.objects.create_user(f"{number}@example.org", password="x", name=name)
    assert [member.name for member in active_members()] == [
        "Ángel",
        "bruno",
        "émile",
        "Frida",
        "Zoe",
    ]
