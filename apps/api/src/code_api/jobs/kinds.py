"""Every kind of job, declared once (part 9 spec, J4): the site it calls (invariant 7: the ten sites
stay, `ai/sites.py`), how long it may wait for a worker, and how long it may run. A kind run inside
a request, not by a worker, is not `background`."""

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class Kind:
    name: str
    site: str
    waits: timedelta  # queued this long with no worker: stuck
    runs: timedelta  # running this long, at the least: stuck
    # What a stuck run says, as its feature said it before part 9: a code and a sentence. Each
    # kind names its own, so none says another feature's code (the second audit).
    interrupted: tuple[str, str]
    # What a run the queue refused says (`jobs.send`): a code and a sentence. Background kinds only.
    unqueued: tuple[str, str] = ("", "")
    calls: int = 1  # model calls in one run; each may take its site's timeout (#583)
    background: bool = True


MINUTES = timedelta(minutes=1)

KINDS: dict[str, Kind] = {
    kind.name: kind
    for kind in (
        # The drafter, then the judge (block-evaluation), up to two redrafts.
        Kind(
            "ai-drafting",
            "page-drafting",
            waits=5 * MINUTES,
            runs=5 * MINUTES,
            interrupted=("CA0505", "Drafting was interrupted. Ask again to start a new proposal."),
            unqueued=(
                "CA0505",
                "Drafting could not be queued. Ask again when the worker is available.",
            ),
        ),
        Kind(
            "skeleton",
            "skeleton-drafting",
            waits=6 * MINUTES,
            runs=6 * MINUTES,
            calls=2,  # the drafter, then the judge
            interrupted=("CA0603", "The outline's drafting was interrupted. Ask again."),
            unqueued=("CA0603", "The outline could not be queued."),
        ),
        Kind(
            "connecting-text",
            "connecting-text",
            waits=2 * MINUTES,
            runs=2 * MINUTES,
            interrupted=("CA0602", "The connecting text was interrupted."),
            unqueued=("CA0602", "The connecting text could not be queued."),
        ),
        # A reviewer's rewrite of one text, answered inside their request.
        Kind(
            "connecting-rewrite",
            "connecting-text",
            waits=2 * MINUTES,
            runs=2 * MINUTES,
            interrupted=("CA0602", "The rewrite was interrupted."),
            background=False,
        ),
        # Answered inside the author's request: claimed and finished there.
        Kind(
            "assistant-turn",
            "assistant",
            waits=2 * MINUTES,
            runs=2 * MINUTES,
            interrupted=("CA0410", "The assistant was interrupted. Ask again."),
            background=False,
        ),
        Kind(
            "request-grouping",
            "request-grouping",
            waits=2 * MINUTES,
            runs=2 * MINUTES,
            interrupted=("CA0605", "Grouping was interrupted; ask for it again."),
            unqueued=("CA0605", "Grouping could not be queued."),
        ),
    )
}


def kind(name: str) -> Kind:
    return KINDS[name]
