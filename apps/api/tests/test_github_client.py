"""The GitHub client (M4.6 spec, M4L.4), against a local HTTP stub: GitHub is never reached."""

import io
import tarfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import jwt
import pytest
from github_stub import KEY, REPO, Stub, serving

from code_api.config.landing import GitHubApp
from code_api.landing import _github as github
from code_api.landing._github import Client, GitHubError, Pull


@pytest.fixture
def stub() -> Iterator[tuple[Stub, GitHubApp]]:
    with serving() as served:
        yield served


def test_the_token_is_traded_for_with_a_signed_jwt_and_kept(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    state.routes[("GET", f"{REPO}/git/ref/heads/main")] = (200, {"object": {"sha": "c0ffee"}})
    client = Client(app)
    assert client.head() == "c0ffee"
    assert client.head() == "c0ffee"
    exchanges = [seen for seen in state.seen if seen[1].endswith("/access_tokens")]
    assert len(exchanges) == 1  # cached until shortly before it expires
    token = exchanges[0][2]["Authorization"].removeprefix("Bearer ")
    claims = jwt.decode(token, KEY.public_key(), algorithms=["RS256"])
    assert claims["iss"] == "123"
    calls = [seen for seen in state.seen if seen[1].endswith("/heads/main")]
    assert calls[0][2]["Authorization"] == "Bearer ghs_test"


def test_a_commit_is_one_tree_on_the_parents(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    state.routes[("GET", f"{REPO}/git/commits/p1")] = (200, {"tree": {"sha": "t1"}})
    state.routes[("POST", f"{REPO}/git/trees")] = (201, {"sha": "t2"})
    state.routes[("POST", f"{REPO}/git/commits")] = (201, {"sha": "c2"})
    sha = Client(app).commit(
        parent="p1", files={"a/x/node.yaml": "id: x\n", "a/x/exam.yaml": None}, message="m"
    )
    assert sha == "c2"
    tree = next(body for method, path, _, body in state.seen if path.endswith("/git/trees"))
    assert tree == {
        "base_tree": "t1",
        "tree": [
            {"path": "a/x/exam.yaml", "mode": "100644", "type": "blob", "sha": None},
            {"path": "a/x/node.yaml", "mode": "100644", "type": "blob", "content": "id: x\n"},
        ],
    }
    commit = next(body for method, path, _, body in state.seen if path.endswith("/git/commits"))
    assert commit == {"message": "m", "tree": "t2", "parents": ["p1"]}


def test_a_malformed_answer_is_an_error_not_a_crash(stub: tuple[Stub, GitHubApp]) -> None:
    # #203: a 2xx without the fields asked for, or an error body that is a list.
    state, app = stub
    state.routes[("GET", f"{REPO}/git/ref/heads/main")] = (200, {"object": {}})
    with pytest.raises(GitHubError, match="not what Studio expected"):
        Client(app).head()
    state.routes[("POST", f"{REPO}/git/refs")] = (500, ["boom"])
    with pytest.raises(GitHubError, match="answered 500") as raised:
        Client(app).branch("b", "c")
    assert raised.value.answered == 500


def test_a_pull_request_is_found_by_its_branch(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    path = f"{REPO}/pulls?head=comeni-project:studio/landing-ab12&state=open"
    state.routes[("GET", path)] = (
        200,
        [{"number": 9, "html_url": "https://github.com/x/pull/9", "node_id": "PR_9"}],
    )
    none = f"{REPO}/pulls?head=comeni-project:studio/landing-none&state=open"
    state.routes[("GET", none)] = (200, [])
    client = Client(app)
    assert client.find_pull("studio/landing-ab12") == Pull(
        number=9, url="https://github.com/x/pull/9", node_id="PR_9"
    )
    assert client.find_pull("studio/landing-none") is None


def test_a_pull_request_is_opened_and_set_to_merge(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    state.routes[("POST", f"{REPO}/pulls")] = (
        201,
        {"number": 7, "html_url": "https://github.com/x/pull/7", "node_id": "PR_7"},
    )
    state.routes[("POST", "/graphql")] = (200, {"data": {"enablePullRequestAutoMerge": {}}})
    client = Client(app)
    pull = client.open_pull(branch="studio/landing-ab12", title="t", body="b")
    assert pull == Pull(number=7, url="https://github.com/x/pull/7", node_id="PR_7")
    client.auto_merge(pull)
    query = next(body for method, path, _, body in state.seen if path == "/graphql")
    assert query["variables"] == {"id": "PR_7"}
    assert "SQUASH" in query["query"]


def test_a_graphql_error_is_an_error(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    state.routes[("POST", "/graphql")] = (200, {"errors": [{"message": "auto-merge is off"}]})
    with pytest.raises(GitHubError, match="auto-merge is off"):
        Client(app).auto_merge(Pull(number=7, url="u", node_id="PR_7"))


def test_a_pull_requests_state_names_its_failed_checks(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    state.routes[("GET", f"{REPO}/pulls/7")] = (
        200,
        {"merged": False, "state": "open", "mergeable": True, "head": {"sha": "h7"}},
    )
    state.routes[("GET", f"{REPO}/commits/h7/check-runs?per_page=100")] = (
        200,
        {
            "check_runs": [
                {"name": "validate", "conclusion": "failure", "html_url": "https://ci/1"},
                {"name": "review", "conclusion": "success", "html_url": "https://ci/2"},
                {"name": "slow", "conclusion": None, "html_url": "https://ci/3"},
            ]
        },
    )
    state.routes[("GET", f"{REPO}/commits/h7/status")] = (200, {"statuses": []})
    found = Client(app).pull_state(7)
    assert (found.merged, found.closed, found.conflict) == (False, False, False)
    assert found.failed == (("validate", "https://ci/1"),)


def test_an_error_is_a_sentence_from_github(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    state.routes[("POST", f"{REPO}/git/refs")] = (422, {"message": "Reference already exists"})
    with pytest.raises(GitHubError, match=r"^GitHub answered 422: Reference already exists\.$"):
        Client(app).branch("studio/landing-ab12", "c2")


def test_a_slow_github_is_a_timeout_not_a_hang(
    stub: tuple[Stub, GitHubApp], monkeypatch: pytest.MonkeyPatch
) -> None:
    state, app = stub
    monkeypatch.setattr(github, "TIMEOUT", 0.2)
    state.delay = 1.0
    with pytest.raises(GitHubError, match="did not answer"):
        Client(app).head()


@pytest.mark.django_db
def test_landing_is_off_without_the_app(settings: Any) -> None:
    settings.CODE_GITHUB_APP = None
    assert github.from_settings() is None


def test_a_failing_commit_status_counts_as_a_failed_check(stub: tuple[Stub, GitHubApp]) -> None:
    # The final review: the content repository's `review` is a commit status, not a check run.
    state, app = stub
    state.routes[("GET", f"{REPO}/pulls/7")] = (
        200,
        {"merged": False, "state": "open", "mergeable": True, "head": {"sha": "h7"}},
    )
    state.routes[("GET", f"{REPO}/commits/h7/check-runs?per_page=100")] = (200, {"check_runs": []})
    state.routes[("GET", f"{REPO}/commits/h7/status")] = (
        200,
        {
            "statuses": [
                {"context": "review", "state": "failure", "target_url": "https://ci/r"},
                {"context": "other", "state": "success", "target_url": "https://ci/o"},
            ]
        },
    )
    assert Client(app).pull_state(7).failed == (("review", "https://ci/r"),)


def test_a_key_github_cannot_use_is_an_error_in_words(stub: tuple[Stub, GitHubApp]) -> None:
    # The final review: a bad PEM raised PyJWT's own error, past every handler.
    _, app = stub
    broken = GitHubApp(
        app_id=app.app_id,
        installation_id="999",
        private_key="not a key",
        repository=app.repository,
        api_url=app.api_url,
    )
    with pytest.raises(GitHubError, match="could not sign in to GitHub as the app"):
        Client(broken).head()


def _tar(members: dict[str, bytes], links: dict[str, str] | None = None) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
        for name, target in (links or {}).items():
            info = tarfile.TarInfo(name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            archive.addfile(info)
    return buffer.getvalue()


def test_a_tarball_is_unpacked_to_its_root(stub: tuple[Stub, GitHubApp], tmp_path: Path) -> None:
    state, app = stub
    state.raw[("GET", f"{REPO}/tarball/c1")] = _tar(
        {"owner-repo-c1/regions.yaml": b"regions: []\n", "owner-repo-c1/a/b/node.yaml": b"id: b\n"}
    )
    root = Client(app).tarball("c1", tmp_path)
    assert root == tmp_path / "owner-repo-c1"
    assert (root / "a" / "b" / "node.yaml").read_text() == "id: b\n"


@pytest.mark.parametrize(
    "members, links",
    [
        ({"owner-repo-c1/../../evil": b"x"}, None),
        ({"/etc/evil": b"x"}, None),
        ({"owner-repo-c1/ok": b"x"}, {"owner-repo-c1/out": "/etc/passwd"}),
    ],
    ids=["dot-dot", "absolute", "link-out"],
)
def test_a_tarball_that_leaves_its_folder_is_refused(
    stub: tuple[Stub, GitHubApp],
    tmp_path: Path,
    members: dict[str, bytes],
    links: dict[str, str] | None,
) -> None:
    state, app = stub
    state.raw[("GET", f"{REPO}/tarball/c1")] = _tar(members, links)
    into = tmp_path / "into"
    into.mkdir()
    with pytest.raises(GitHubError, match="tarball"):
        Client(app).tarball("c1", into)
    assert not (tmp_path / "evil").exists()


def test_a_tarball_past_the_cap_is_refused(
    stub: tuple[Stub, GitHubApp], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, app = stub
    monkeypatch.setattr(github, "MAX_TARBALL", 10)
    state.raw[("GET", f"{REPO}/tarball/c1")] = _tar({"owner-repo-c1/big": b"x" * 1000})
    with pytest.raises(GitHubError, match="larger than"):
        Client(app).tarball("c1", tmp_path)


@pytest.mark.parametrize(
    "status, held", [("identical", True), ("ahead", True), ("behind", False), ("diverged", False)]
)
def test_contains_reads_compares_status(
    stub: tuple[Stub, GitHubApp], status: str, held: bool
) -> None:
    state, app = stub
    state.routes[("GET", f"{REPO}/compare/m1...h1")] = (200, {"status": status, "files": []})
    assert Client(app).contains("m1", "h1") is held


def test_a_merged_pull_request_names_its_merge_commit(stub: tuple[Stub, GitHubApp]) -> None:
    state, app = stub
    state.routes[("GET", f"{REPO}/pulls/7")] = (
        200,
        {
            "merged": True,
            "state": "closed",
            "mergeable": None,
            "merge_commit_sha": "m7",
            "head": {"sha": "h7"},
        },
    )
    state.routes[("GET", f"{REPO}/commits/h7/check-runs?per_page=100")] = (200, {"check_runs": []})
    state.routes[("GET", f"{REPO}/commits/h7/status")] = (200, {"statuses": []})
    assert Client(app).pull_state(7).merge_commit == "m7"
