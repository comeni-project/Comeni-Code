"""One rule for who may judge what they wrote (invariant 5; part 10 spec, A4)."""

from typing import Any

import pytest

from code_api.accounts.services import Judging, judging

pytestmark = pytest.mark.django_db


def test_judging_says_who_may_judge(ada: Any, grace: Any, otto: Any) -> None:
    assert judging(ada, wrote=False) is Judging.TOO_LOW  # an author judges nothing
    assert judging(grace, wrote=False) is Judging.OTHER
    assert judging(grace, wrote=True) is Judging.WROTE_IT
    assert judging(otto, wrote=True) is Judging.OWN
    assert Judging.OWN.needs_reason and Judging.OWN.allowed
    assert not Judging.WROTE_IT.allowed and not Judging.OTHER.needs_reason
