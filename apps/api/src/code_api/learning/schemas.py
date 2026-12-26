"""What the evidence routes answer, beside the shapes the browser sends."""

from code_api.errors import Message


class EvidenceRefusedOut(Message):
    """Nothing was kept; `entry` is the batch's index of the entry refused, if one was, so the
    browser stops resending it (final review)."""

    entry: int | None
