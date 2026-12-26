"""A connecting text's one writer (part 10 spec, A4): a person's edit or approval, a rewrite and its
answer, each logged as a review event; and a bundle's generated texts, logged as they always were
(not at all)."""

from collections.abc import Mapping

from code_api.accounts.services import User
from code_api.tracks.models import ConnectingText, RouteBundle, TextReviewEvent


def _reviewed(
    item: ConnectingText,
    action: str,
    fields: Mapping[str, object],
    *,
    by: User | None,
    note: str = "",
    logs: bool = True,
) -> None:
    """The text's fields that change, its state among them; a logged action takes a new version
    and its event. A rewrite that failed (`logs=False`) only puts the state back."""
    for name, value in fields.items():
        setattr(item, name, value)
    if logs:
        item.version += 1
    item.save(update_fields=[*fields, *(["version"] if logs else [])])
    if logs:
        TextReviewEvent.objects.create(
            text=item, actor=by, action=action, version=item.version, note=note, body=item.text
        )


def _generated(bundle: RouteBundle, values: dict[str, str]) -> None:
    """The model's texts for a bundle, each ready for review."""
    for item in bundle.connecting_texts.all():
        text = values[item.key]
        flags = ["Contains an external link"] if "http" in text.lower() else []
        changes = {"text": text, "origin": "model", "state": "ready", "flags": flags}
        _reviewed(item, "generated", changes, by=None, logs=False)
