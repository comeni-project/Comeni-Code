"""What the assistant holds of a person: their private chats (M8.1 D4)."""

from typing import ClassVar

from code_api.accounts.services import Personal, User
from code_api.assist.models import AssistantSession


class Chats(Personal):
    """A member's own chats, in their export and gone when they are forgotten. A suggestion they
    accepted is the draft's by then, and stays with it."""

    key: ClassVar[str] = "assistant"

    def export(self, user: User) -> list[dict[str, object]]:
        chats = AssistantSession.objects.filter(owner=user).order_by("created_at", "pk")
        return [
            {
                "draft": str(chat.draft.public_id),
                "created_at": chat.created_at.isoformat(),
                "turns": [
                    {
                        "at": turn.created_at.isoformat(),
                        "you": turn.user_text,
                        "assistant": turn.answer,
                        "suggested": [action.instruction for action in turn.actions.all()],
                    }
                    for turn in chat.turns.all()
                ],
            }
            for chat in chats.select_related("draft").prefetch_related("turns__actions")
        ]

    def forget(self, user: User) -> None:
        AssistantSession.objects.filter(owner=user).delete()
