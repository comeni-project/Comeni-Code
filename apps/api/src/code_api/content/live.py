"""The live index, read once per applied build and kept in memory (spec N3; #103).

A build never changes once applied, so its nodes are read whole the first time a request asks for
it, as the `Node` documents the rebuild wrote, and every read after is a dictionary lookup. A newer
build is noticed by its id, which costs one small query per request.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cached_property

from django.db import connection, transaction

from code_api.codec import from_text
from code_api.content import models
from code_api.content._builds import readable
from code_api.content.index import INDEX_LOCK
from code_schema import Level, Link, Node, Provider, Region
from code_weaver.graph import Graph, Need, Topic


@dataclass(frozen=True)
class LiveIndex:
    """One applied build: its nodes in id order, their folders, and the registries it was read
    against. `build` is None before any build was applied."""

    build: int | None
    commit: str = ""  # what it was built from, and from which kind of source
    source: str = ""
    nodes: Mapping[str, Node] = field(default_factory=dict)
    folders: Mapping[str, str] = field(default_factory=dict)
    digests: Mapping[str, str] = field(default_factory=dict)  # a draft records its node's
    # Every name of a node renamed or removed, with its id; a removed one's is not in `nodes`.
    names: Mapping[str, str] = field(default_factory=dict)
    regions: Mapping[str, Region] = field(default_factory=dict)  # regions.yaml's order
    providers: Mapping[str, Provider] = field(default_factory=dict)

    def id_of(self, name: str) -> str:
        """The id of the node that has, or had, this name; the name itself when nobody did."""
        return self.names.get(name, name)

    def taken(self, name: str) -> bool:
        """Whether a node has this name or had it."""
        return name in self.nodes or name in self.names

    @cached_property
    def graph(self) -> Graph:
        topics = [
            Topic(
                id=node.id,
                region=node.region,
                level=node.level.value,
                needs=tuple(Need(link.node, link.reason) for link in node.needs),
            )
            for node in self.nodes.values()
        ]
        return Graph(topics, list(self.regions), [level.value for level in Level])

    @cached_property
    def needed_by(self) -> Mapping[str, tuple[tuple[Node, Link], ...]]:
        """Each node's needs turned round: the nodes that need it, with their link."""
        found: dict[str, list[tuple[Node, Link]]] = {node_id: [] for node_id in self.nodes}
        for node in self.nodes.values():
            for link in node.needs:
                found[link.node].append((node, link))
        return {node_id: tuple(pairs) for node_id, pairs in found.items()}


_held: LiveIndex | None = None


def _applied() -> int | None:
    return readable().order_by("-pk").values_list("pk", flat=True).first()


def current() -> LiveIndex:
    """The latest applied build, read once."""
    global _held
    newest = _applied()
    if _held is None or _held.build != newest:
        _held = _read()
    return _held


def forget() -> None:
    """Read the index again on the next request: for a test that changes a registry row."""
    global _held
    _held = None


def _read() -> LiveIndex:
    with transaction.atomic():
        # The rebuild's lock, shared: no rebuild commits while the build and its rows are read.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock_shared(%s)", [INDEX_LOCK])
        rows = list(models.Node.objects.order_by("id"))
        applied = readable().order_by("-pk").first()
        return LiveIndex(
            build=None if applied is None else applied.pk,
            commit="" if applied is None else applied.commit,
            source="" if applied is None else applied.source,
            nodes={row.id: from_text(Node, row.document) for row in rows},
            folders={row.id: row.folder for row in rows},
            digests={row.id: row.digest for row in rows},
            names=dict(models.NodeName.objects.values_list("name", "node_id")),
            regions={
                row.id: Region(id=row.id, name=row.name)
                for row in models.Region.objects.order_by("position")
            },
            providers={
                row.id: Provider(
                    id=row.id,
                    name=row.name,
                    licences=tuple(row.licences),
                    embed=row.embed,
                    players=tuple(row.players),
                )
                for row in models.Provider.objects.order_by("position")
            },
        )


def node(node_id: str) -> Node | None:
    return current().nodes.get(node_id)


def image(node_id: str, file: str) -> tuple[bytes, str] | None:
    """A landed node's image file and its media type (M6IM.3); None on a miss."""
    found = models.NodeImage.objects.filter(node_id=node_id, file=file).first()
    return None if found is None else (bytes(found.data), found.media_type)


def image_files(node_id: str) -> dict[str, bytes]:
    """A landed node's image files by name: what a draft starts from."""
    rows = models.NodeImage.objects.filter(node_id=node_id).order_by("file")
    return {row.file: bytes(row.data) for row in rows}


def image_shas(node_id: str) -> dict[str, str]:
    """A landed node's image files by name, as their sha256: what review compares (#354)."""
    return dict(models.NodeImage.objects.filter(node_id=node_id).values_list("file", "sha256"))
