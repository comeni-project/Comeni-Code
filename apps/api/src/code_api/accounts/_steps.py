"""What the accounts add to setting a site up (settings 3, L5)."""

from collections.abc import Iterator

from code_api.accounts.models import User
from code_api.steps import Step


def steps() -> Iterator[Step]:
    yield Step(
        says="Add the people you run it with",
        done=User.objects.filter(is_active=True).exclude(role="").count() > 1,
        needed=False,
        link="/studio/people",
    )
