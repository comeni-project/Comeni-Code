"""A site that follows published packages (self-hosting part 4, P5–P8), against a local web server:
GitHub is never reached. Needs Compose's Postgres and Redis."""

import shutil
import threading
import time
from collections.abc import Iterator
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.utils import timezone
from fake_github import FakeGitHub
from places import SALMON

from code_api.accounts.models import User
from code_api.celery import at_start
from code_api.content import live
from code_api.content import services as content
from code_api.content._builds import FORMAT
from code_api.content.models import ContentPackage, IndexBuild
from code_api.drafts import services as drafts
from code_api.landing import services as landing
from code_api.landing.management.commands import first_content
from code_api.landing.services import GitHubSource, PackageSource
from code_schema.packages import Package, write_package

pytestmark = pytest.mark.django_db


def commit(version: int) -> str:
    return f"{version:040x}"


@pytest.fixture(autouse=True)
def _fresh_clock() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def published(tmp_path: Path) -> Any:
    """`published(13)`: Salmon's nodes as version 13, one body saying so; `broken` has a problem."""

    def make(version: int, *, broken: bool = False) -> bytes:
        root = shutil.copytree(SALMON, tmp_path / f"v{version}{'b' * broken}", dirs_exist_ok=True)
        body = root / "transcriptomics" / "tpm" / "body.md"
        body.write_text(f"{body.read_text(encoding='utf-8')}\nVersion {version}.\n")
        if broken:
            (root / "regions.yaml").write_text("- id: 7\n", encoding="utf-8")
        return write_package(root, Package(version=version, commit=commit(version)))

    return make


class Server:
    """One file at one address, as a release's *latest* is."""

    def __init__(self) -> None:
        self.data: bytes | None = None
        self.etag = '"e1"'
        self.cut = False  # says its whole size and sends half
        self.status = 200
        self.encoding = ""  # a Content-Encoding some servers give a .tar.gz
        self.asked: list[str | None] = []  # each request's If-None-Match
        self.address = ""

    def offer(self, data: bytes, etag: str) -> None:
        self.data, self.etag = data, etag


@pytest.fixture
def server() -> Iterator[Server]:
    state = Server()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/latest":
                self.send_response(302)
                self.send_header("Location", "/file")
                self.end_headers()
                return
            seen = self.headers.get("If-None-Match")
            state.asked.append(seen)
            if state.data is None or state.status != 200:
                self.send_error(state.status if state.status != 200 else 404)
                return
            if seen == state.etag:
                self.send_response(304)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("ETag", state.etag)
            self.send_header("Content-Length", str(len(state.data)))
            if state.encoding:
                self.send_header("Content-Encoding", state.encoding)
            self.end_headers()
            self.wfile.write(state.data[: len(state.data) // 2] if state.cut else state.data)

        def log_message(self, *args: object) -> None:
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    state.address = f"http://127.0.0.1:{http.server_port}/latest"
    yield state
    http.shutdown()


@pytest.fixture
def source(server: Server) -> PackageSource:
    return PackageSource(server.address)


def shown() -> int | None:
    """The version learners read, by the words in its body."""
    live.forget()
    node = live.node("tpm")
    if live.current().build is None or node is None:
        return None
    return int(str(node.blocks[-1]).split("Version ")[1].split(".")[0])


def kept() -> list[int]:
    return list(ContentPackage.objects.order_by("version").values_list("version", flat=True))


def tomorrow() -> None:
    cache.clear()


def upgraded(monkeypatch: pytest.MonkeyPatch, *, stricter: bool = False) -> None:
    """The app after an upgrade: other code reads the content, and other documents are kept."""
    monkeypatch.setattr("code_api.content._builds.reader", lambda: "newer")
    monkeypatch.setattr("code_api.content.index.reader", lambda: "newer")
    if stricter:
        IndexBuild.objects.update(format="earlier")
    live.forget()


def test_the_first_package_is_shown(source: PackageSource, server: Server, published: Any) -> None:
    server.offer(published(13), '"a"')
    done = landing.follow(source)
    assert done.build is not None and done.build.problems == []
    assert (done.build.version, done.build.commit, done.build.source) == (13, commit(13), "package")
    assert (shown(), kept(), server.asked) == (13, [13], [None])


def test_it_asks_once_a_day_and_nothing_new_costs_no_download(
    source: PackageSource, server: Server, published: Any
) -> None:
    server.offer(published(13), '"a"')
    landing.follow(source)
    assert landing.follow(source).build is None
    assert server.asked == [None]
    tomorrow()
    assert landing.follow(source).build is None
    assert server.asked == [None, '"a"']
    server.offer(published(14), '"b"')
    tomorrow()
    landing.follow(source)
    assert (shown(), kept()) == (14, [13, 14])


def test_versions_only_go_forward(source: PackageSource, server: Server, published: Any) -> None:
    server.offer(published(13), '"a"')
    landing.follow(source)
    server.offer(published(12), '"old"')
    tomorrow()
    assert landing.follow(source).build is None
    assert (shown(), kept()) == (13, [13])


def test_one_that_cannot_be_read_leaves_the_site_as_it_is_until_newer_code_can(
    source: PackageSource, server: Server, published: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    server.offer(published(13), '"a"')
    landing.follow(source)
    server.offer(published(14, broken=True), '"b"')
    tomorrow()
    refused = landing.follow(source).build
    assert refused is not None and (refused.outcome, refused.version) == ("refused", 14)
    assert (shown(), kept()) == (13, [13, 14])
    assert landing.follow(source).build is None  # and it settles
    upgraded(monkeypatch)
    asked = len(server.asked)
    again = landing.follow(source).build
    assert again is not None and again.version == 14  # tried again, from the kept copy
    assert len(server.asked) == asked


def test_an_upgrade_that_refuses_the_newest_shows_the_older_in_the_same_round(
    source: PackageSource, server: Server, published: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    server.offer(published(13), '"a"')
    landing.follow(source)
    server.offer(published(14, broken=True), '"b"')
    tomorrow()
    landing.follow(source)
    upgraded(monkeypatch, stricter=True)
    assert shown() is None
    landing.follow(source)
    assert shown() == 13


def test_it_rebuilds_with_the_network_off(
    source: PackageSource, server: Server, published: Any
) -> None:
    server.offer(published(13), '"a"')
    landing.follow(source)
    IndexBuild.objects.all().delete()
    server.status = 503
    tomorrow()
    landing.follow(source)
    assert shown() == 13


def test_a_failure_to_ask_is_tried_again_within_the_hour(
    source: PackageSource, server: Server, published: Any
) -> None:
    server.offer(published(13), '"a"')
    server.status = 503
    assert landing.follow(source).build is None
    landing.follow(source)
    assert len(server.asked) == 1  # not every five minutes
    assert 0 < cache.get(landing.ASKED_KEY)["again"] - time.time() <= 3600


def test_a_download_cut_short_is_taken_whole_the_next_time(
    source: PackageSource, server: Server, published: Any
) -> None:
    server.offer(published(13), '"a"')
    server.cut = True
    assert landing.follow(source).build is None
    assert kept() == []
    server.cut = False
    tomorrow()
    landing.follow(source)
    assert (server.asked, shown()) == ([None, None], 13)


def test_what_is_not_a_package_or_too_large_is_not_kept(
    source: PackageSource, server: Server, published: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    server.offer(b"<html>Sign in to the network</html>", '"a"')
    landing.follow(source)
    assert kept() == []
    monkeypatch.setattr("code_api.landing._packages.MAX_PACKAGE", 1000)
    server.offer(published(13), '"b"')
    tomorrow()
    landing.follow(source)
    assert kept() == []


def test_after_an_older_database_is_restored_it_asks_as_if_for_the_first_time(
    source: PackageSource, server: Server, published: Any
) -> None:
    server.offer(published(13), '"a"')
    landing.follow(source)
    server.offer(published(14), '"b"')
    tomorrow()
    landing.follow(source)
    ContentPackage.objects.filter(version=14).delete()  # the backup was made before it
    IndexBuild.objects.filter(version=14).delete()
    tomorrow()
    landing.follow(source)
    assert (server.asked[-1], shown()) == ('"a"', 14)


def test_two_are_kept_at_most(source: PackageSource, server: Server, published: Any) -> None:
    for version in (13, 14, 15):
        server.offer(published(version), f'"{version}"')
        tomorrow()
        landing.follow(source)
    server.offer(published(16, broken=True), '"16"')
    tomorrow()
    landing.follow(source)
    server.offer(published(17, broken=True), '"17"')
    tomorrow()
    landing.follow(source)
    assert (shown(), kept()) == (15, [15, 17])


def test_another_address_is_asked_without_the_first_ones_tag(
    source: PackageSource, server: Server, published: Any
) -> None:
    server.offer(published(13), '"a"')
    landing.follow(source)
    landing.follow(PackageSource(server.address.replace("/latest", "/file")))  # and at once
    assert server.asked == [None, None]
    assert kept() == [13]


def test_a_site_moved_from_main_to_packages_and_back(
    source: PackageSource, server: Server, published: Any, otto: User
) -> None:
    fake = FakeGitHub(main="c1")
    landing.follow(GitHubSource(fake))
    draft = drafts.open_existing("tpm", by=otto)
    server.offer(published(13), '"a"')
    landing.follow(source)
    assert shown() == 13
    back = landing.follow(GitHubSource(fake)).build
    assert back is not None and (back.commit, back.source) == ("c1", "github")
    draft.refresh_from_db()
    assert draft.state == "open"


@pytest.mark.parametrize("where", ["kept", "arriving"])
def test_a_full_disk_refuses_no_package(
    source: PackageSource,
    server: Server,
    published: Any,
    monkeypatch: pytest.MonkeyPatch,
    where: str,
) -> None:
    server.offer(published(13), '"a"')
    if where == "kept":
        landing.follow(source)
        IndexBuild.objects.all().delete()
    with monkeypatch.context() as broken:

        def full(*_: object, **__: object) -> None:
            raise OSError(28, "No space left on device")

        broken.setattr("tarfile.TarFile.extractall", full)
        if where == "kept":
            with pytest.raises(OSError, match="No space"):
                landing.follow(source)
        else:
            assert landing.follow(source).build is None
    assert not IndexBuild.objects.exists()
    if where == "arriving":
        tomorrow()
    landing.follow(source)
    assert shown() == 13


def test_it_asks_at_once_when_nothing_is_kept(
    source: PackageSource, server: Server, published: Any
) -> None:
    """The database was made again, and Redis was not."""
    server.offer(published(13), '"a"')
    landing.follow(source)
    ContentPackage.objects.all().delete()
    IndexBuild.objects.all().delete()
    landing.follow(source)
    assert shown() == 13


def test_a_server_that_names_the_gzip_an_encoding(
    source: PackageSource, server: Server, published: Any
) -> None:
    server.offer(published(13), '"a"')
    server.encoding = "x-gzip"
    landing.follow(source)
    assert shown() == 13


def test_a_download_that_never_ends_is_given_up(
    source: PackageSource, server: Server, published: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    server.offer(published(13), '"a"')
    monkeypatch.setattr("code_api.landing._packages.WHOLE", -1)
    assert landing.follow(source).build is None
    assert kept() == []


# ── By hand (P8), the settings (P5) and the start ───────────────────────────────────────────────


@pytest.fixture
def by_hand(settings: Any) -> None:
    settings.CODE_GITHUB_APP = settings.CODE_CONTENT_ROOT = None
    settings.CODE_CONTENT_PACKAGES = "files"


@pytest.mark.usefixtures("by_hand")
def test_a_refused_package_is_said_even_when_an_older_one_is_built(
    published: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    file = tmp_path / "content.tar.gz"
    file.write_bytes(published(13))
    call_command("rebuild_index", package=file)
    upgraded(monkeypatch, stricter=True)
    file.write_bytes(published(14, broken=True))
    with pytest.raises(SystemExit):
        call_command("rebuild_index", package=file)
    said = capsys.readouterr()
    assert "content 14 cannot be read" in said.err and "content 13, 26 nodes" in said.out
    assert shown() == 13


@pytest.mark.usefixtures("by_hand")
def test_a_package_from_disk(
    published: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    file = tmp_path / "content.tar.gz"
    file.write_bytes(published(13))
    call_command("rebuild_index", package=file)
    assert (shown(), kept()) == (13, [13])
    assert "content 13" in capsys.readouterr().out
    file.write_bytes(published(12))
    call_command("rebuild_index", package=file)  # 13 is shown already, and stays
    assert "content 13 is kept, which is newer" in capsys.readouterr().out
    file.write_bytes(published(14, broken=True))
    with pytest.raises(SystemExit) as stopped:
        call_command("rebuild_index", package=file)
    assert stopped.value.code == 1
    said = capsys.readouterr().err
    assert "content 14 cannot be read by this version of Comeni Code" in said
    assert shown() == 13
    with pytest.raises(SystemExit):  # nor the second time it is given
        call_command("rebuild_index", package=file)
    assert "content 14 cannot be read" in capsys.readouterr().err
    file.write_bytes(b"no")
    with pytest.raises(CommandError, match="CS0711"):
        call_command("rebuild_index", package=file)


def test_a_package_from_disk_needs_a_site_that_follows_packages(
    settings: Any, published: Any, tmp_path: Path
) -> None:
    """Else the next round would put the other source's content back."""
    settings.CODE_GITHUB_APP = settings.CODE_CONTENT_ROOT = settings.CODE_CONTENT_PACKAGES = None
    file = tmp_path / "content.tar.gz"
    file.write_bytes(published(13))
    with pytest.raises(CommandError, match="CODE_CONTENT_PACKAGES"):
        call_command("rebuild_index", package=file)
    assert kept() == []


def test_the_setting_chooses_the_source(settings: Any, by_hand: None) -> None:
    assert landing.configured_source() == PackageSource(None)
    settings.CODE_CONTENT_PACKAGES = "https://example.org/x.tar.gz"
    assert landing.configured_source() == PackageSource("https://example.org/x.tar.gz")


def test_a_round_runs_when_the_worker_starts() -> None:
    assert "code_api.landing._follow.follow_main" in at_start()


# ── A site's first lessons (self-hosting part 7, I6) ─────────────────────────────────────────────


def first(tmp_path: Path, data: bytes | None) -> str:
    file = tmp_path / "content.tar.gz"
    if data is not None:
        file.write_bytes(data)
    out = StringIO()
    call_command("first_content", str(file), stdout=out, stderr=out)
    return out.getvalue()


@pytest.fixture
def site(settings: Any, server: Server) -> Server:
    settings.CODE_CONTENT_PACKAGES = server.address
    return server


def test_a_new_site_shows_what_its_release_came_with(
    site: Server, published: Any, tmp_path: Path
) -> None:
    site.status = 503
    assert "Content 13: " in first(tmp_path, published(13))
    assert shown() == 13


def test_a_new_site_shows_newer_lessons_when_there_are_some(
    site: Server, published: Any, tmp_path: Path
) -> None:
    site.offer(published(14), '"a"')
    assert "Content 14: " in first(tmp_path, published(13))
    assert shown() == 14


def test_a_newer_package_nobody_can_read_yet_stops_no_first_start(
    site: Server, published: Any, tmp_path: Path
) -> None:
    site.offer(published(14, broken=True), '"a"')
    said = first(tmp_path, published(13))
    assert "content 14 cannot be read by this release" in said and "Content 13: " in said
    assert shown() == 13


@pytest.mark.parametrize("given", [None, b"damaged"])
def test_a_site_without_lessons_does_not_open(
    site: Server, tmp_path: Path, given: bytes | None
) -> None:
    site.status = 503
    with pytest.raises(CommandError, match="no lessons"):
        first(tmp_path, given)


def test_content_with_no_lessons_in_it_opens_nothing(site: Server, tmp_path: Path) -> None:
    site.status = 503
    IndexBuild.objects.create(
        commit="c", version=1, outcome="applied", source="package", format=FORMAT, node_count=0
    )
    with pytest.raises(CommandError, match="no lessons"):
        first(tmp_path, None)


def test_a_first_start_waits_for_the_workers_round(
    site: Server, published: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits = []
    follow = landing.follow

    def seen(source: Any, *, wait: bool = False) -> Any:
        waits.append(wait)
        return follow(source, wait=wait)

    monkeypatch.setattr(first_content, "follow", seen)
    first(tmp_path, published(13))
    assert waits == [True, True]


def test_a_closed_site_asks_for_no_newer_lessons(
    site: Server, published: Any, tmp_path: Path, settings: Any
) -> None:
    settings.CODE_CLOSED = True
    site.offer(published(14), '"a"')
    assert "Content 13: " in first(tmp_path, published(13)) and site.asked == []


def test_only_the_newest_kept_counts_as_asked_for(site: Server, published: Any) -> None:
    for version in (13, 14):
        content.keep(published(version))
    long_ago = timezone.now() - timedelta(days=9)
    ContentPackage.objects.update(asked_at=long_ago)
    content.asked()
    dated = ContentPackage.objects.filter(asked_at__gt=long_ago)
    assert list(dated.values_list("version", flat=True)) == [14]


def test_the_next_start_builds_nothing(site: Server, published: Any, tmp_path: Path) -> None:
    site.offer(published(14), '"a"')
    first(tmp_path, published(13))
    builds = IndexBuild.objects.count()
    assert "Content 14: " in first(tmp_path, None)
    assert IndexBuild.objects.count() == builds


def test_a_site_where_lessons_are_written_may_open_empty(settings: Any, tmp_path: Path) -> None:
    settings.CODE_CONTENT_PACKAGES = None
    assert "may open empty" in first(tmp_path, None)


def test_health_says_when_there_is_nothing_to_read(site: Server, published: Any) -> None:
    from code_api.health import checks

    with pytest.raises(RuntimeError, match="no lessons"):
        checks.content()
    site.offer(published(13), '"a"')
    landing.follow(PackageSource(site.address))
    checks.content()
    IndexBuild.objects.all().delete()


def test_health_does_not_mind_an_empty_writing_site(settings: Any) -> None:
    from code_api.health import checks

    settings.CODE_CONTENT_PACKAGES = None
    checks.content()
