from collections.abc import Iterator

import pytest
from fake_releases import GitHub


@pytest.fixture
def github() -> Iterator[GitHub]:
    fake = GitHub()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()
