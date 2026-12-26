"""A test's edit request, from a body it already holds (part 7 spec, E4)."""

from typing import Any


def edit_body(kind: str, body: dict[str, Any], **fields: Any) -> dict[str, Any]:
    """`{revision, edit}` for `POST …/edits`: `body`'s revision, its other fields the edit's."""
    rest = {name: value for name, value in body.items() if name not in ("revision", "ai_proposal")}
    sent: dict[str, Any] = {"revision": body["revision"], "edit": {"kind": kind, **fields, **rest}}
    if body.get("ai_proposal") is not None:
        sent["proposal"] = body["ai_proposal"]
    return sent
