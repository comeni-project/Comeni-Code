"""A draft keeps the digest of its node, not of the whole build, and `folder` says it is where the
draft was opened (self-hosting part 3, I6)."""

import hashlib
from typing import Any

from django.db import migrations

LIVE = ("open", "submitted", "approved")


def node_digest(texts: dict[str, str], images: dict[str, bytes]) -> str:
    """`NodeFiles.digest` as it was when this was written."""
    held = {path: text.encode() for path, text in texts.items()}
    held |= {f"images/{name}": data for name, data in images.items()}
    digest = hashlib.sha256()
    for path, data in sorted(held.items()):
        digest.update(path.encode() + b"\0" + len(data).to_bytes(8, "big") + data)
    return digest.hexdigest()


def from_the_first_revision(apps: Any, schema_editor: Any) -> None:
    """A live draft's first revision holds its node as it was opened. No other lands again."""
    asset = apps.get_model("drafts", "Asset").objects
    for draft in (
        apps.get_model("drafts", "Draft").objects.filter(state__in=LIVE).exclude(base_digest="")
    ):
        first = draft.revisions.get(number=1)
        names = first.images or {}
        images = {name: bytes(asset.get(sha256=sha).data) for name, sha in names.items()}
        draft.base_digest = node_digest(first.texts, images)
        draft.save(update_fields=["base_digest"])


class Migration(migrations.Migration):
    dependencies = [("drafts", "0002_alter_draft_state")]

    operations = [
        migrations.RenameField("draft", "folder", "opened_in"),
        migrations.RunPython(from_the_first_revision, migrations.RunPython.noop),
    ]
