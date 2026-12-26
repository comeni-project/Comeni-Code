"""A draft's images (M6.3 spec, M6IM.3–M6IM.4): added, replaced, removed and served, each one save.
Needs Compose's Postgres."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from places import SALMON

from code_api.accounts.models import User
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.drafts.services import Asset, Draft

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

PNG = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64
PNG2 = b"\x89PNG\r\n\x1a\n" + b"\x02" * 64
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'
CREDIT = {
    "alt": "Paths that meet at a few knots.",
    "author": "Ada Lovelace",
    "source": "own work",
    "licence": "CC BY 4.0",
}


@pytest.fixture
def client(ada: User) -> Client:
    client = Client()
    client.force_login(ada)
    return client


def opened(client: Client) -> str:
    answer = client.post("/api/studio/drafts", {"node_id": "tpm"}, content_type="application/json")
    assert answer.status_code == 201, answer.content
    return str(answer.json()["public_id"])


def upload(client: Client, draft: str, revision: int, edit: dict[str, Any], data: bytes) -> Any:
    """A file and its edit, as Studio sends them: the edit as JSON beside the file."""
    name = edit["record"]["file"]
    body = json.dumps({"revision": revision, "edit": edit})
    form = {"body": body, "upload": SimpleUploadedFile(name, data)}
    return client.post(f"/api/studio/drafts/{draft}/images", form)


def placed(name: str = "knots.png", caption: str = "Where the paths meet.", **credit: Any) -> Any:
    record = {"file": name, **CREDIT, **credit}
    return {"kind": "add-image", "at": 0, "caption": caption, "record": record}


def add(
    client: Client, draft: str, data: bytes = PNG, name: str = "knots.png", **extra: Any
) -> Any:
    return upload(client, draft, 1, placed(name, **extra), data)


def edit(client: Client, draft: str, revision: int, sent: dict[str, Any]) -> Any:
    return client.post(
        f"/api/studio/drafts/{draft}/edits",
        {"revision": revision, "edit": sent},
        content_type="application/json",
    )


RENEWED = {"kind": "set-image-record", "record": {"file": "knots.png", **CREDIT}}


def test_an_upload_adds_the_file_its_record_and_its_block(client: Client) -> None:
    draft = opened(client)
    answer = add(client, draft)
    assert answer.status_code == 200, answer.content
    node = answer.json()["draft"]["node"]
    assert node["blocks"][0] == {
        "kind": "image",
        "file": "knots.png",
        "caption": "Where the paths meet.\n",
    }
    assert node["images"] == [{"file": "knots.png", **CREDIT}]
    served = client.get(f"/api/studio/drafts/{draft}/images/knots.png")
    assert served.status_code == 200
    assert served["Content-Type"] == "image/png"
    assert served.content == PNG
    latest = drafts.latest(Draft.objects.get(public_id=draft))
    assert set(latest.images) == {"knots.png"}
    assert Asset.objects.get(sha256=latest.images["knots.png"]).size == len(PNG)


def test_an_svg_is_refused_with_its_code(client: Client) -> None:
    draft = opened(client)
    answer = add(client, draft, data=SVG)
    assert answer.status_code == 422
    assert "CS0913" in {problem["code"] for problem in answer.json()["problems"]}
    assert drafts.latest(Draft.objects.get(public_id=draft)).number == 1


def test_an_nc_licence_is_refused(client: Client) -> None:
    draft = opened(client)
    answer = add(client, draft, licence="CC BY-NC 4.0")
    assert answer.status_code == 422
    assert "CS0906" in {problem["code"] for problem in answer.json()["problems"]}


def test_a_replaced_file_is_a_new_revision_with_a_new_sha(client: Client) -> None:
    draft = opened(client)
    add(client, draft)
    before = drafts.latest(Draft.objects.get(public_id=draft)).images["knots.png"]
    answer = upload(client, draft, 2, RENEWED, PNG2)
    assert answer.status_code == 200, answer.content
    latest = drafts.latest(Draft.objects.get(public_id=draft))
    assert (latest.number, latest.images["knots.png"] != before) == (3, True)
    assert client.get(f"/api/studio/drafts/{draft}/images/knots.png").content == PNG2


def test_a_record_is_edited_alone(client: Client) -> None:
    draft = opened(client)
    add(client, draft)
    record = {"file": "knots.png", **CREDIT, "alt": "Grey paths meeting at three knots."}
    answer = edit(client, draft, 2, {"kind": "set-image-record", "record": record})
    assert answer.status_code == 200, answer.content
    assert (
        answer.json()["draft"]["node"]["images"][0]["alt"] == "Grey paths meeting at three knots."
    )


def test_removing_an_image_takes_its_block_record_and_file(client: Client) -> None:
    draft = opened(client)
    add(client, draft)
    answer = edit(client, draft, 2, {"kind": "remove-image", "file": "knots.png"})
    assert answer.status_code == 200, answer.content
    node = answer.json()["draft"]["node"]
    assert node["images"] == []
    assert all(block["kind"] != "image" for block in node["blocks"])
    assert drafts.latest(Draft.objects.get(public_id=draft)).images == {}


def test_an_image_is_a_review_key_and_a_new_file_changes_it(client: Client) -> None:
    from code_api.review._keys import review_keys, same

    draft = opened(client)
    add(client, draft)
    row = Draft.objects.get(public_id=draft)

    def image_key() -> Any:
        node, _ = drafts.node_of(row)
        assert node is not None
        [key] = [k for k in review_keys(node, drafts.latest(row).images) if k.kind == "image"]
        return key

    before = image_key()
    assert before.content.record.licence == "CC BY 4.0"
    upload(client, draft, 2, RENEWED, PNG2)
    assert not same(before, image_key())


# ── From Commons (M6IM.4): the client is stubbed; test_commons.py covers it ──────────────────

COMMONS = "https://commons.wikimedia.org/wiki/File:Kmers.png"


def credited(licence: str = "CC BY-SA 4.0") -> Any:
    from code_api.drafts._commons import Credit

    return Credit(
        title="File:Kmers.png",
        author="Jane Doe",
        source="https://commons.wikimedia.org/wiki/File:Kmers.png",
        licence=licence,
        licences=(licence,),
        file="kmers.png",
        thumb_url="https://upload.wikimedia.org/kmers.png",
    )


def test_a_commons_link_is_looked_up_before_saving(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("code_api.drafts._commons.look_up", lambda link: credited())
    answer = client.get("/api/studio/drafts/commons", {"link": COMMONS})
    assert answer.status_code == 200, answer.content
    assert answer.json() == {
        "file": "kmers.png",
        "author": "Jane Doe",
        "source": "https://commons.wikimedia.org/wiki/File:Kmers.png",
        "licence": "CC BY-SA 4.0",
        "thumb_url": "https://upload.wikimedia.org/kmers.png",
    }


def test_an_image_from_commons_comes_with_its_credit(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    from code_api.drafts._commons import Fetched

    monkeypatch.setattr("code_api.drafts._commons.fetch", lambda link: Fetched(credited(), PNG))
    draft = opened(client)
    answer = client.post(
        f"/api/studio/drafts/{draft}/images/commons",
        {
            "revision": 1,
            "link": COMMONS,
            "at": 0,
            "caption": "Reads cut into k-mers.",
            "alt": "Three reads cut into overlapping k-mers.",
        },
        content_type="application/json",
    )
    assert answer.status_code == 200, answer.content
    [record] = answer.json()["draft"]["node"]["images"]
    assert (record["file"], record["author"], record["licence"]) == (
        "kmers.png",
        "Jane Doe",
        "CC BY-SA 4.0",
    )


def test_commons_refusing_is_said_in_words(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    from code_api.drafts._commons import CommonsError

    def refuse(link: str) -> Any:
        raise CommonsError(
            "File:Kmers.png is under CC BY-NC 2.0; an image here must be CC0, public domain, "
            "CC BY or CC BY-SA."
        )

    monkeypatch.setattr("code_api.drafts._commons.fetch", refuse)
    draft = opened(client)
    answer = client.post(
        f"/api/studio/drafts/{draft}/images/commons",
        {"revision": 1, "link": COMMONS, "at": 0, "caption": "C.", "alt": "A."},
        content_type="application/json",
    )
    assert (answer.status_code, answer.json()["code"]) == (422, "CA0226")
    assert "CC BY-NC 2.0" in answer.json()["detail"]


def test_opening_an_indexed_node_copies_its_images(client: Client) -> None:
    answer = client.post(
        "/api/studio/drafts", {"node_id": "de-bruijn-graphs"}, content_type="application/json"
    )
    assert answer.status_code == 201, answer.content
    draft = answer.json()["public_id"]
    served = client.get(f"/api/studio/drafts/{draft}/images/kmers-in-a-row.png")
    assert served.status_code == 200
    assert served.content.startswith(b"\x89PNG")


def test_a_draft_without_that_image_is_404(client: Client) -> None:
    draft = opened(client)
    answer = client.get(f"/api/studio/drafts/{draft}/images/nope.png")
    assert (answer.status_code, answer.json()["code"]) == (404, "CA0225")


def test_review_shows_every_block_kind_and_an_images_record(client: Client) -> None:
    # #350: math and example blocks reached review with nothing to read; an image brings its record.
    from code_api.review._keys import review_keys
    from code_api.review.schemas import _content

    answer = client.post(
        "/api/studio/drafts", {"node_id": "de-bruijn-graphs"}, content_type="application/json"
    )
    row = Draft.objects.get(public_id=answer.json()["public_id"])
    node, _ = drafts.node_of(row)
    assert node is not None
    keys = {k.kind: k for k in review_keys(node, drafts.latest(row).images)}
    assert _content(keys["math"], None).block is not None
    assert _content(keys["example"], None).block is not None
    image = _content(keys["image"], None)
    assert image.block is not None and image.block.kind == "image"
    assert image.image is not None and image.image.licence == "CC BY 4.0"


def test_a_second_image_of_the_same_name_gets_a_free_name(client: Client) -> None:
    # #355: clipboard pastes are all image.png; neither replaces the other.
    draft = opened(client)
    add(client, draft)
    answer = upload(client, draft, 2, placed(caption="Another."), PNG2)
    assert answer.status_code == 200, answer.content
    files = [image["file"] for image in answer.json()["draft"]["node"]["images"]]
    assert files == ["knots.png", "knots-2.png"]
    assert client.get(f"/api/studio/drafts/{draft}/images/knots.png").content == PNG
    assert client.get(f"/api/studio/drafts/{draft}/images/knots-2.png").content == PNG2


def test_a_landed_image_is_the_same_in_review(client: Client) -> None:
    # #354: the live node's keys carry the landed files' sha256, so an untouched image is same.
    from code_api.content import live
    from code_api.review._keys import review_keys, same

    answer = client.post(
        "/api/studio/drafts", {"node_id": "de-bruijn-graphs"}, content_type="application/json"
    )
    row = Draft.objects.get(public_id=answer.json()["public_id"])
    node, _ = drafts.node_of(row)
    landed = live.node("de-bruijn-graphs")
    assert node is not None and landed is not None
    [now] = [k for k in review_keys(node, drafts.latest(row).images) if k.kind == "image"]
    [was] = [
        k for k in review_keys(landed, live.image_shas("de-bruijn-graphs")) if k.kind == "image"
    ]
    assert same(was, now)


def test_an_upload_needs_no_source(client: Client) -> None:
    """#360: author and licence are the credit; a source is optional."""
    draft = opened(client)
    answer = add(client, draft, source=None)
    assert answer.status_code == 200, answer.content
    assert answer.json()["draft"]["node"]["images"] == [
        {"file": "knots.png", **CREDIT, "source": None}
    ]


def test_an_indexed_image_without_a_source_reads_as_none(client: Client, tmp_path: Path) -> None:
    root = tmp_path / "content"
    shutil.copytree(SALMON, root)
    record = root / "algorithms" / "de-bruijn-graphs" / "node.yaml"
    record.write_text(record.read_text().replace("    source: own work\n", ""))
    rebuild_index(root)
    images = client.get("/api/nodes/de-bruijn-graphs").json()["images"]
    assert images[0]["source"] is None
