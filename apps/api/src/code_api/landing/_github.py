"""Studio's GitHub client (M4.6 spec, M4L.2, M4L.4): the few calls a landing makes, as the app.

No checkout: a commit is a tree built on `main`'s, through the Git Data API. The app signs a JWT
with its key and trades it for an installation token, kept until shortly before it expires. Every
call has a timeout, and every failure is a `GitHubError` whose message is a sentence.
"""

import base64
import functools
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import jwt
import requests
from django.conf import settings

from code_api.config.landing import GitHubApp
from code_api.errors import DomainError
from code_api.landing.models import GitHubLink
from code_api.site import authoring
from code_schema.packages import BadArchive, unpack

TIMEOUT: float = 10
MAX_TARBALL = 500 * 1024 * 1024  # bytes; text and images, each image at most 2 MB (M6IM.3)
API_VERSION = "2022-11-28"
_EARLY = 300  # a token is renewed five minutes before it expires


class GitHubError(DomainError):
    """A step GitHub did not complete; the message is a sentence, `answered` GitHub's status if
    any."""

    code, status = "CA0311", 502

    def __init__(self, message: str, answered: int | None = None) -> None:
        super().__init__(message)
        self.answered = answered


def _expected[**P, R](method: Callable[P, R]) -> Callable[P, R]:
    """An answer without the fields a call reads is a `GitHubError`, never a KeyError (#203)."""

    @functools.wraps(method)
    def call(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return method(*args, **kwargs)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise GitHubError(
                f"GitHub's answer was not what Studio expected ({type(error).__name__}: {error})."
            ) from error

    return call


@dataclass(frozen=True)
class Pull:
    number: int
    url: str
    node_id: str


@dataclass(frozen=True)
class PullState:
    merged: bool
    closed: bool
    conflict: bool
    failed: tuple[tuple[str, str], ...]  # each failed check's name and link
    merge_commit: str = ""  # GitHub's merge commit, once merged (M4F.3)


@dataclass(frozen=True)
class Me:
    slug: str  # its bot is `<slug>[bot]`
    page: str  # where it is seen and installed
    settings: str  # where its owner changes its permissions


@dataclass(frozen=True)
class Installed:
    id: str
    permissions: dict[str, str]
    suspended: bool


class GitHub(Protocol):
    def head(self) -> str: ...
    def commit(self, *, parent: str, files: dict[str, str | bytes | None], message: str) -> str: ...
    def branch(self, name: str, sha: str) -> None: ...
    def delete_branch(self, name: str) -> None: ...
    def open_pull(self, *, branch: str, title: str, body: str) -> Pull: ...
    def auto_merge(self, pull: Pull) -> None: ...
    def pull_state(self, number: int) -> PullState: ...
    def close_pull(self, number: int) -> None: ...
    def find_pull(self, branch: str) -> Pull | None: ...
    def tarball(self, commit: str, into: Path) -> Path: ...
    def contains(self, ancestor: str, commit: str) -> bool: ...


_tokens: dict[GitHubApp, tuple[str, float]] = {}  # by the whole App: a new key asks anew
_tokens_lock = threading.Lock()


def forget_tokens() -> None:
    """For tests: the next call trades for a new token."""
    with _tokens_lock:
        _tokens.clear()


FAILED = {"failure", "timed_out", "cancelled", "action_required", "startup_failure"}


class Client:
    def __init__(self, app: GitHubApp, *, timeout: float | None = None) -> None:
        self.app = app
        self.timeout = TIMEOUT if timeout is None else timeout
        self.repo = f"{app.api_url}/repos/{app.repository}"

    # ── transport ──────────────────────────────────────────────────────────────────────────────

    def _send(self, method: str, url: str, token: str, body: object = None) -> Any:
        try:
            answer = requests.request(
                method,
                url,
                json=body,
                timeout=self.timeout,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": API_VERSION,
                },
            )
        except requests.Timeout as error:
            raise GitHubError(f"GitHub did not answer within {self.timeout} seconds.") from error
        except requests.RequestException as error:
            raise GitHubError(f"GitHub could not be reached: {error}.") from error
        if answer.status_code == 204:
            return None
        try:
            data = answer.json()
        except ValueError:
            data = {}
        if answer.status_code >= 400:
            said = data.get("message") if isinstance(data, dict) else None
            message = str(said or answer.reason).rstrip(".")
            raise GitHubError(
                f"GitHub answered {answer.status_code}: {message}.", answer.status_code
            )
        if not isinstance(data, dict | list):
            raise GitHubError("GitHub's answer was not what Studio expected (not JSON).")
        return data

    def _token(self) -> str:
        """The installation token. Any failure to sign or to read the answer — a key PyJWT cannot
        use, an answer without its token — is a `GitHubError` (the final review)."""
        try:
            return self._signed_in()
        except GitHubError:
            raise
        except Exception as error:
            raise GitHubError(
                f"Studio could not sign in to GitHub as the app ({type(error).__name__}: {error})."
            ) from error

    def _signed_in(self) -> str:
        with _tokens_lock:
            kept = _tokens.get(self.app)
            if kept is not None and kept[1] - _EARLY > time.time():
                return kept[0]
            url = f"{self.app.api_url}/app/installations/{self.app.installation_id}/access_tokens"
            data = self._send("POST", url, self._signed())
            expires = datetime.fromisoformat(data["expires_at"]).timestamp()
            _tokens[self.app] = (data["token"], expires)
            return str(data["token"])

    def _signed(self) -> str:
        """As the App itself, before it is anyone's installation."""
        now = int(time.time())
        claims = {"iat": now - 60, "exp": now + 540, "iss": self.app.app_id}
        return jwt.encode(claims, self.app.private_key, algorithm="RS256")

    def _call(self, method: str, path: str, body: object = None) -> Any:
        return self._send(method, f"{self.repo}{path}", self._token(), body)

    # ── what an App can say of itself (settings 1, S6) ──────────────────────────────────────────

    @_expected
    def me(self) -> Me:
        data = self._send("GET", f"{self.app.api_url}/app", self._signed())
        slug, page = str(data["slug"]), str(data["html_url"])
        owner = data.get("owner") or {}
        of = f"/organizations/{owner['login']}" if owner.get("type") == "Organization" else ""
        root = page.removesuffix(f"/apps/{slug}")
        return Me(slug, page, f"{root}{of}/settings/apps/{slug}/permissions")

    @_expected
    def installed(self) -> Installed | None:
        """Its installation on the repository, or None: not installed there, or no such one."""
        try:
            data = self._send("GET", f"{self.repo}/installation", self._signed())
        except GitHubError as error:
            if error.answered == 404:
                return None
            raise
        return Installed(
            id=str(data["id"]),
            permissions=dict(data["permissions"]),
            suspended=data.get("suspended_at") is not None,
        )

    @_expected
    def text(self, path: str) -> str | None:
        """A file of `main`, or None when there is none."""
        try:
            data = self._call("GET", f"/contents/{path}?ref=main")
        except GitHubError as error:
            if error.answered == 404:
                return None
            raise
        return base64.b64decode(data["content"]).decode()

    # ── the calls a landing makes ───────────────────────────────────────────────────────────────

    @_expected
    def head(self) -> str:
        return str(self._call("GET", "/git/ref/heads/main")["object"]["sha"])

    @_expected
    def commit(self, *, parent: str, files: dict[str, str | bytes | None], message: str) -> str:
        """Text goes inline in the tree; an image becomes a blob first (M6IM.3); None deletes."""
        base_tree = self._call("GET", f"/git/commits/{parent}")["tree"]["sha"]
        entries: list[dict[str, object]] = []
        for path, held in sorted(files.items()):
            entry: dict[str, object] = {"path": path, "mode": "100644", "type": "blob"}
            if held is None:
                entry["sha"] = None
            elif isinstance(held, bytes):
                encoded = base64.b64encode(held).decode()
                blob = self._call("POST", "/git/blobs", {"content": encoded, "encoding": "base64"})
                entry["sha"] = blob["sha"]
            else:
                entry["content"] = held
            entries.append(entry)
        tree = self._call("POST", "/git/trees", {"base_tree": base_tree, "tree": entries})
        made = self._call(
            "POST", "/git/commits", {"message": message, "tree": tree["sha"], "parents": [parent]}
        )
        return str(made["sha"])

    def branch(self, name: str, sha: str) -> None:
        self._call("POST", "/git/refs", {"ref": f"refs/heads/{name}", "sha": sha})

    def delete_branch(self, name: str) -> None:
        self._call("DELETE", f"/git/refs/heads/{name}")

    @_expected
    def open_pull(self, *, branch: str, title: str, body: str) -> Pull:
        data = self._call(
            "POST", "/pulls", {"title": title, "body": body, "head": branch, "base": "main"}
        )
        return Pull(number=int(data["number"]), url=str(data["html_url"]), node_id=data["node_id"])

    @_expected
    def auto_merge(self, pull: Pull) -> None:
        query = (
            "mutation($id: ID!) { enablePullRequestAutoMerge("
            "input: {pullRequestId: $id, mergeMethod: SQUASH}) { clientMutationId } }"
        )
        data = self._send(
            "POST",
            f"{self.app.api_url}/graphql",
            self._token(),
            {"query": query, "variables": {"id": pull.node_id}},
        )
        if data.get("errors"):
            message = str(data["errors"][0].get("message", "an error")).rstrip(".")
            raise GitHubError(f"GitHub did not turn on auto-merge: {message}.")

    @_expected
    def pull_state(self, number: int) -> PullState:
        pull = self._call("GET", f"/pulls/{number}")
        runs = self._call("GET", f"/commits/{pull['head']['sha']}/check-runs?per_page=100")
        failed = tuple(
            (run["name"], run["html_url"])
            for run in runs.get("check_runs", [])
            if run.get("conclusion") in FAILED
        )
        # Commit statuses too: the content repository's `review` is one (M4L.6).
        combined = self._call("GET", f"/commits/{pull['head']['sha']}/status")
        failed += tuple(
            (status["context"], status.get("target_url") or "")
            for status in combined.get("statuses", [])
            if status.get("state") in ("failure", "error")
        )
        return PullState(
            merged=bool(pull["merged"]),
            closed=pull["state"] == "closed" and not pull["merged"],
            conflict=pull.get("mergeable") is False,
            failed=failed,
            merge_commit=str(pull.get("merge_commit_sha") or "") if pull["merged"] else "",
        )

    def close_pull(self, number: int) -> None:
        self._call("PATCH", f"/pulls/{number}", {"state": "closed"})

    @_expected
    def find_pull(self, branch: str) -> Pull | None:
        """The open pull request from a branch: a timeout on opening one may still have made it."""
        owner = self.app.repository.split("/")[0]
        found = self._call("GET", f"/pulls?head={owner}:{branch}&state=open")
        if not found:
            return None
        data = found[0]
        return Pull(number=int(data["number"]), url=str(data["html_url"]), node_id=data["node_id"])

    def tarball(self, commit: str, into: Path) -> Path:
        """A commit's content, unpacked in `into`; its root folder is returned. GitHub answers
        with a redirect to a signed download, which `requests` follows without our token. The
        archive is capped in size and unpacked by `code_schema`, which refuses paths and links
        that leave the folder (M4F.2)."""
        url = f"{self.repo}/tarball/{commit}"
        archive = into / f"{commit}.tar.gz"
        try:
            with requests.get(
                url,
                stream=True,
                timeout=TIMEOUT,
                headers={
                    "Authorization": f"Bearer {self._token()}",
                    "X-GitHub-Api-Version": API_VERSION,
                },
            ) as answer:
                if answer.status_code >= 400:
                    raise GitHubError(
                        f"GitHub answered {answer.status_code} for the tarball of {commit}.",
                        answer.status_code,
                    )
                size = 0
                with archive.open("wb") as out:
                    for chunk in answer.iter_content(chunk_size=1 << 16):
                        size += len(chunk)
                        if size > MAX_TARBALL:
                            raise GitHubError(
                                f"The tarball of {commit} is larger than {MAX_TARBALL} bytes."
                            )
                        out.write(chunk)
        except requests.Timeout as error:
            raise GitHubError(f"GitHub did not answer within {TIMEOUT} seconds.") from error
        except requests.RequestException as error:
            raise GitHubError(f"GitHub could not be reached: {error}.") from error
        try:
            with archive.open("rb") as packed:
                unpack(packed, into)
        except (BadArchive, OSError) as error:
            raise GitHubError(f"The tarball of {commit} cannot be used: {error}.") from error
        finally:
            archive.unlink(missing_ok=True)
        roots = [path for path in into.iterdir() if path.is_dir()]
        if len(roots) != 1:
            raise GitHubError(f"The tarball of {commit} has {len(roots)} top folders, not one.")
        return roots[0]

    @_expected
    def contains(self, ancestor: str, commit: str) -> bool:
        """Whether `commit` has `ancestor` in its history: compare's status only, never its file
        list (which stops at 300 files)."""
        status = self._call("GET", f"/compare/{ancestor}...{commit}")["status"]
        return status in ("identical", "ahead")


def the_app() -> GitHubApp | None:
    """`.env`'s App, else the one an operator linked, once it is installed (settings 1, S5)."""
    if not authoring():  # published packages: a link kept from before is not used
        return None
    given: GitHubApp | None = settings.CODE_GITHUB_APP
    if given is not None:
        return given
    row = GitHubLink.objects.exclude(installation_id="").first()
    return None if row is None else row.app()


def configured() -> bool:
    return the_app() is not None


def repository() -> str | None:
    """Where lessons land now; None while GitHub is not connected."""
    app = the_app()
    return None if app is None else app.repository


def reaches(where: str, now: str | None) -> bool:
    """Whether `now`, what `repository()` said, is the repository a landing began in. GitHub reads
    a name in any case. A landing from before they were kept (blank) is where the App is."""
    return now is not None and where.lower() in ("", now.lower())


def from_settings() -> GitHub | None:
    app = the_app()
    return None if app is None else Client(app)
