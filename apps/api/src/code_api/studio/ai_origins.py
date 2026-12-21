"""Revision evidence follows explicit edits; similarity is not authorship."""

from typing import Any

from code_schema import Node


def snapshot(node: Node) -> dict[str, Any]:
    return {} if node.provenance is None else node.provenance.json()["items"]
