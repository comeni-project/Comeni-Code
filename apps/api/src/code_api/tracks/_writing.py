"""A connecting text's one writer (part 10 spec, A4): a person's edit or approval, a rewrite and its
answer, each logged as a review event; and a bundle's generated texts, logged as they always were
(not at all)."""

from collections.abc import Mapping

from code_api.accounts.services import User
from code_api.tracks._flags import flags
from code_api.tracks.models import ConnectingText, RouteBundle, TextReviewEvent


def _reviewed(
    item: ConnectingText,
    action: str,
    fields: Mapping[str, object],
    *,
    by: User,
    note: str = "",
) -> None:
    """A reviewer's action on a text: the fields that change, its state among them, a new version
    and the event that says so."""
    for name, value in fields.items():
        setattr(item, name, value)
    item.version += 1
    item.save(update_fields=[*fields, "version"])
    TextReviewEvent.objects.create(
        text=item, actor=by, action=action, version=item.version, note=note, body=item.text
    )


def _restored(item: ConnectingText, fields: Mapping[str, object]) -> None:
    """Fields a reviewer did not act on (the model's texts, a rewrite that failed putting the
    state back): written, with no new version and nothing logged."""
    for name, value in fields.items():
        setattr(item, name, value)
    item.save(update_fields=[*fields])


def _generated(bundle: RouteBundle, values: dict[str, str]) -> None:
    """The model's texts for a bundle, each ready for review."""
    for item in bundle.connecting_texts.all():
        text = values[item.key]
        changes = {
            "text": text,
            "origin": "model",
            "state": "ready",
            "flags": flags(text, item.context),
        }
        _restored(item, changes)
