"""What AI adds to setting a site up (settings 3, L5)."""

from collections.abc import Iterator

from code_api.ai.resolve import ai_configured
from code_api.steps import Step


def steps() -> Iterator[Step]:
    yield Step(says="Connect a model", done=ai_configured(), needed=False, link="/studio/ai")
