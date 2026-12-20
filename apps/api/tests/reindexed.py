"""Changing the live index under a test, as a rebuild would: one node's document, as written."""

from dataclasses import replace
from typing import Any

from code_api.codec import to_text
from code_api.content import live
from code_api.content.models import Node


def changed(node_id: str, **fields: Any) -> None:
    """The indexed node with `fields` changed, as if a build had written it so."""
    found = live.node(node_id)
    assert found is not None
    stored(node_id, to_text(replace(found, **fields)))


def stored(node_id: str, document: str) -> None:
    """The node's stored document replaced by `document`, as written."""
    Node.objects.filter(id=node_id).update(document=document)
    live.forget()
