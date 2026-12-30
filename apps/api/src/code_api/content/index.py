"""Rebuild the index from a content folder, all or nothing (spec M1P5.5).

The only code that writes the index. It reads with `read_content`, the call content CI makes, so
the app and CI never disagree about what a valid node is. It does not run git and does not choose
the folder: the caller passes both.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from django.db import connection, transaction

from code_api.codec import to_text
from code_api.content._builds import FORMAT, latest, reader
from code_api.content.models import IndexBuild, Node, NodeImage, NodeName, Provider, Region
from code_schema import Content, read_content
from code_schema.files import IMAGE_FOLDER
from code_schema.images import sniff
from code_schema.names import REGISTRY as NAME_REGISTRY
from code_schema.providers import REGISTRY as PROVIDER_REGISTRY
from code_schema.regions import REGISTRY

# Any fixed number: it names the transaction-scoped lock two rebuilds take in turn.
INDEX_LOCK = 5_172_031


def content_digest(root: Path, content: Content) -> str:
    """SHA-256 over the registries, and every node's id, folder and digest.

    Files outside the nodes (a README, .github/) do not change the index, so they do not change
    the digest. Each part says its size, so no two different contents hash alike by moving bytes.
    """
    parts = [
        (name.encode(), (root / name).read_bytes())
        for name in (REGISTRY, PROVIDER_REGISTRY, NAME_REGISTRY)
        if (root / name).is_file()
    ]
    for node_id, folder in sorted(content.folders.items()):
        parts += [
            (node_id.encode(), folder.encode()),
            (node_id.encode(), content.digests.get(node_id, "").encode()),
        ]
    digest = hashlib.sha256()
    for name, data in parts:
        digest.update(name + b"\0" + len(data).to_bytes(8, "big") + data)
    return digest.hexdigest()


def _region_rows(content: Content) -> list[Region]:
    return [
        Region(id=region.id, name=region.name, position=position)
        for position, region in enumerate(content.regions.values())
    ]


def _provider_rows(content: Content) -> list[Provider]:
    return [
        Provider(
            id=provider.id,
            name=provider.name,
            position=position,
            licences=list(provider.licences),
            embed=provider.embed,
            players=list(provider.players),
        )
        for position, provider in enumerate(content.providers.values())
    ]


def _node_rows(content: Content) -> list[Node]:
    return [
        Node(
            id=node.id,
            folder=content.folders[node.id],
            digest=content.digests[node.id],
            document=to_text(node),
        )
        for node in content.nodes.values()
    ]


def _name_rows(content: Content) -> list[NodeName]:
    return [NodeName(name=name, node_id=of) for name, of in content.names.owners.items()]


def _image_rows(root: Path, content: Content) -> list[NodeImage]:
    """Each node's image files, from its folder (M6IM.3)."""
    rows: list[NodeImage] = []
    for node in content.nodes.values():
        folder = root / content.folders[node.id] / IMAGE_FOLDER
        for image in node.images:
            data = (folder / image.file).read_bytes()
            rows.append(
                NodeImage(
                    node_id=node.id,
                    file=image.file,
                    media_type=sniff(data) or "application/octet-stream",
                    sha256=hashlib.sha256(data).hexdigest(),
                    data=data,
                )
            )
    return rows


def _attempt(
    root: Path, content: Content, commit: str, source: str, version: int | None
) -> IndexBuild:
    """The build this content makes, not yet written."""
    outcome = IndexBuild.Outcome.REFUSED if content.errors else IndexBuild.Outcome.APPLIED
    return IndexBuild(
        format=FORMAT,
        reader=reader(),
        outcome=outcome,
        digest=content_digest(root, content),
        commit=commit,
        source=source,
        version=version,
        node_count=len(content.folders if content.errors else content.nodes),
        problems=[str(problem) for problem in content.errors],
    )


def _write(root: Path, content: Content, made: IndexBuild) -> IndexBuild:
    if content.errors:
        made.save()
        return made
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [INDEX_LOCK])
        NodeImage.objects.all().delete()
        Node.objects.all().delete()
        NodeName.objects.all().delete()
        Region.objects.all().delete()
        Provider.objects.all().delete()
        Region.objects.bulk_create(_region_rows(content))
        Provider.objects.bulk_create(_provider_rows(content))
        Node.objects.bulk_create(_node_rows(content))
        NodeName.objects.bulk_create(_name_rows(content))
        NodeImage.objects.bulk_create(_image_rows(root, content))
        made.save()
        return made


def rebuild_index(
    root: Path, *, commit: str = "", source: str = "", version: int | None = None
) -> IndexBuild:
    """Replace the index with `root`'s content, or change nothing and record why.

    A refusal is an outcome, returned; only an unexpected failure while applying raises, after
    the transaction has rolled back and left the old index standing.
    """
    content = read_content(root)
    return _write(root, content, _attempt(root, content, commit, source, version))


# What makes two attempts the same one. The problems too: a stray file outside every node refuses
# a build without changing its digest.
SAME = ("format", "reader", "outcome", "digest", "commit", "source", "version", "problems")


def refresh_index(
    root: Path, *, commit: str = "", source: str = "", version: int | None = None
) -> IndexBuild | None:
    """`rebuild_index`, unless the latest attempt was this one already: then nothing is written,
    and None (#614)."""
    content = read_content(root)
    made, last = _attempt(root, content, commit, source, version), latest()
    if last is not None and all(getattr(last, name) == getattr(made, name) for name in SAME):
        return None
    return _write(root, content, made)
