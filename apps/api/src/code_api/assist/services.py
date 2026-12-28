"""Model help with a draft: proposals and their scores, and the assistant (M5, S15). Other apps use
only the names in `__all__`. A proposal's outcome is written only by `_accepting`."""

from collections.abc import Iterable

from code_api.ai.services import NoSuchPrompt
from code_api.assist._accepting import (
    accept,
    check_figure,
    chosen,
    discard,
    public_receipt,
    save_figure,
)
from code_api.assist._asking import Ask, Passage, ask
from code_api.assist._assistant import (
    BadMessage,
    CannotTurn,
    Listed,
    NoSuchSession,
    create_session,
    list_sessions,
    send_turn,
    session_of,
)
from code_api.assist._edits import payload, target_of
from code_api.assist._kinds import KindName, ProposalKind
from code_api.assist._refusals import (
    BadSource,
    CopyChanged,
    DraftingError,
    InvalidEdit,
    ModelRefused,
    NoSuchProposal,
    ProposalClosed,
    Unresolved,
    WrongTarget,
)
from code_api.assist._running import draft_with_ai, run
from code_api.assist._sites import NEW_FIGURE, text_digest
from code_api.assist.models import (
    AssistantAction,
    AssistantSession,
    AssistantTurn,
    DraftProposal,
    DraftScore,
    ProposalState,
)
from code_api.drafts.services import Draft
from code_schema import Node
from code_schema.provenance import digest

__all__ = [
    "KindName",
    "ProposalKind",
    "NEW_FIGURE",
    "Ask",
    "AssistantAction",
    "AssistantSession",
    "AssistantTurn",
    "BadMessage",
    "BadSource",
    "CannotTurn",
    "CopyChanged",
    "DraftProposal",
    "ProposalState",
    "DraftScore",
    "DraftingError",
    "InvalidEdit",
    "Listed",
    "ModelRefused",
    "NoSuchPrompt",
    "NoSuchProposal",
    "NoSuchSession",
    "Passage",
    "ProposalClosed",
    "Unresolved",
    "WrongTarget",
    "accept",
    "ask",
    "check_figure",
    "chosen",
    "create_session",
    "discard",
    "draft_with_ai",
    "list_sessions",
    "public_receipt",
    "run",
    "save_figure",
    "scores",
    "send_turn",
    "session_of",
    "still_judged",
    "target_of",
    "text_digest",
]


def scores(drafts: Iterable[Draft]) -> dict[int, list[DraftScore]]:
    """Every judge's score of each draft, by the draft's key, in one query."""
    held = list(drafts)
    found: dict[int, list[DraftScore]] = {draft.pk: [] for draft in held}
    for score in DraftScore.objects.filter(draft__in=held).select_related("revision"):
        found[score.draft_id].append(score)
    return found


def still_judged(score: DraftScore, node: Node) -> bool:
    """Whether the content the judge scored is still what `node` holds at its target."""
    try:
        return score.content_digest == digest(payload(node, score.target))
    except DraftingError:
        return False
