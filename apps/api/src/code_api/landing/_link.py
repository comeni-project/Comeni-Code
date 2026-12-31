"""Linking the GitHub App Studio lands as, from the Settings page (settings 1, S5 to S9).

However the App came, `check` is the one judge of it: it asks GitHub, as the App. An operator
gives an App they have (`link`), or makes one on GitHub and comes back with a code (`begin`,
`made`). The key is kept sealed and never leaves here."""

import base64
import json
import re
import secrets as random
from collections.abc import Iterator

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from django.conf import settings
from django.contrib.sessions.backends.base import SessionBase
from django.db import transaction
from django.utils import timezone

from code_api import secrets
from code_api.accounts.services import User
from code_api.config.landing import GitHubApp
from code_api.errors import DomainError
from code_api.landing._follow import follow_main
from code_api.landing._github import TIMEOUT, Client, GitHubError, Installed, Me
from code_api.landing.models import GitHubLink, Landing
from code_api.landing.schemas import GitHubOut, GitHubProblemOut, NewAppOut

# What a landing does: a commit and its pull request, then what the checks said of them.
NEEDS = {"contents": "write", "pull_requests": "write", "checks": "read", "statuses": "read"}
NAMES = {"pull_requests": "Pull requests", "statuses": "Commit statuses"}
WRITERS_FILE = ".github/studio-app"  # the App our content repository trusts, where there is one
SESSION_KEY = "code_github_new"
_CODE = re.compile(r"[A-Za-z0-9_-]{1,200}")
_REPOSITORY = re.compile(r"[\w.-]+/[\w.-]+")


class NotTheApp(DomainError):
    """The id, the key or the repository is not one GitHub knows."""

    code, status = "CA0313", 422


class NotStartedHere(DomainError):
    code = "CA0314"
    says = "This page did not start that, or it was more than an hour ago. Create the App again."


class LinkedInFiles(DomainError):
    code = "CA0315"
    says = "The GitHub App is set in .env, which wins over this page."


class StillLanding(DomainError):
    code = "CA0316"
    says = "A landing is under way in this repository. Wait for it, or close it, first."


def _html() -> str:
    """Where people see what the API serves: GitHub's own, or an institution's server."""
    api: str = settings.CODE_GITHUB_API_URL
    return "https://github.com" if api == "https://api.github.com" else api.removesuffix("/api/v3")


def _repository(given: str) -> str:
    name = given.strip().removeprefix(f"{_html()}/").removesuffix("/").removesuffix(".git")
    if _REPOSITORY.fullmatch(name) is None:
        raise NotTheApp("The repository is written as owner/name.")
    return name


def _key(given: str) -> tuple[str, str]:
    """A key file's text, and the fingerprint GitHub lists it by."""
    text = given.replace("\\n", "\n").strip() + "\n"
    try:
        key = serialization.load_pem_private_key(text.encode(), password=None)
    except ValueError, TypeError:
        key = None
    if not isinstance(key, RSAPrivateKey):
        raise NotTheApp("That is not a GitHub App's key file. GitHub calls it a private key, .pem.")
    public = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    digest = hashes.Hash(hashes.SHA256())
    digest.update(public)
    return text, f"SHA256:{base64.b64encode(digest.finalize()).decode()}"


def _free_to_change(repository: str | None) -> None:
    """Not under a landing: its branch and pull request are in the repository it began in."""
    if settings.CODE_GITHUB_APP is not None:
        raise LinkedInFiles()
    row = GitHubLink.objects.first()
    if row is None or row.repository == repository:
        return
    under_way = [Landing.State.PENDING, Landing.State.OPEN, Landing.State.FAILED]
    if Landing.objects.filter(state__in=under_way).exists():
        raise StillLanding()


# ── The check ──


def _problems(client: Client, me: Me, there: Installed | None) -> Iterator[GitHubProblemOut]:
    """What is wrong, each with where it is mended. The first that stops it ends the look."""
    repository = client.app.repository
    if there is None:
        yield GitHubProblemOut(
            says=f"{me.slug} is not installed on {repository} yet.",
            fix="Install it on GitHub",
            link=f"{me.page}/installations/new",
            stops=True,
        )
        return
    if there.suspended:
        yield GitHubProblemOut(
            says=f"{me.slug} is suspended on {repository}.",
            fix="See it on GitHub",
            link=me.page,
            stops=True,
        )
        return
    for name, level in NEEDS.items():
        given = there.permissions.get(name)
        if given != "write" and given != level:
            called = NAMES.get(name, name.capitalize())
            yield GitHubProblemOut(
                says=f"{me.slug} needs the repository permission {called}: {level}.",
                fix="Change it in the App's settings, then accept it where it is installed",
                link=me.page,
                stops=level == "write",
            )
    client = Client(
        GitHubApp(
            client.app.app_id, there.id, client.app.private_key, repository, client.app.api_url
        )
    )
    trusted = client.text(WRITERS_FILE)
    bot = f"{me.slug}[bot]"
    if trusted is not None and bot.lower() not in trusted.lower().split():
        yield GitHubProblemOut(
            says=f"{repository} does not trust {bot} yet, so each landing waits for a maintainer.",
            fix=f"Add a line {bot} to {WRITERS_FILE}",
            link=f"{_html()}/{repository}/edit/main/{WRITERS_FILE}",
            stops=False,
        )


def _judged(app_id: str, key: str, fingerprint: str, repository: str, by: User | None) -> None:
    """Ask GitHub about this App, and keep it with what was found."""
    client = Client(GitHubApp(app_id, "", key, repository, settings.CODE_GITHUB_API_URL))
    try:
        me = client.me()
    except GitHubError as error:
        if error.answered in (401, 404):
            raise NotTheApp(f"GitHub does not accept this key for App {app_id}.") from error
        raise
    there = client.installed()
    found = list(_problems(client, me, there))
    works = there is not None and not any(problem.stops for problem in found)
    kept = {
        "app_id": app_id,
        "slug": me.slug,
        "page": me.page,
        "key_sealed": secrets.seal(key),
        "fingerprint": fingerprint,
        "repository": repository,
        "installation_id": there.id if there is not None and works else "",
        "found": [problem.model_dump() for problem in found],
        "checked_at": timezone.now(),
    }
    with transaction.atomic():
        _free_to_change(repository)
        GitHubLink.objects.update_or_create(
            id=GitHubLink.ONLY, defaults=kept if by is None else kept | {"linked_by": by}
        )
        if works:  # lessons come from there now, without waiting for beat
            transaction.on_commit(follow_main.delay)


def state() -> GitHubOut:
    given: GitHubApp | None = settings.CODE_GITHUB_APP
    if given is not None:
        return GitHubOut(
            status="on", locked=True, app_id=given.app_id, repository=given.repository, problems=[]
        )
    row = GitHubLink.objects.first()
    if row is None:
        return GitHubOut(
            status="off", locked=False, repository=settings.CODE_CONTENT_REPOSITORY, problems=[]
        )
    problems = [GitHubProblemOut(**found) for found in row.found]
    if row.app() is None:
        lost = "Its key cannot be read any more, since this site's own key changed."
        problems = [GitHubProblemOut(says=lost, fix="Connect it again", link=row.page, stops=True)]
    stopped = row.installation_id == "" or any(problem.stops for problem in problems)
    return GitHubOut(
        status="waiting" if stopped else "on",
        locked=False,
        app_id=row.app_id,
        name=row.slug,
        page=row.page,
        fingerprint=row.fingerprint,
        repository=row.repository,
        problems=problems,
        checked_at=row.checked_at,
    )


def link(app_id: str, key: str, repository: str, *, by: User) -> GitHubOut:
    """An App they have, by its id and its key file (S7)."""
    app_id, where = app_id.strip(), _repository(repository)
    if not app_id.isascii() or not app_id.isalnum():
        raise NotTheApp("The App ID is the number on the App's page on GitHub.")
    _free_to_change(where)
    text, fingerprint = _key(key)
    _judged(app_id, text, fingerprint, where, by)
    return state()


def check() -> GitHubOut:
    """Ask GitHub again about the App that is linked."""
    row = GitHubLink.objects.first()
    app = None if row is None or settings.CODE_GITHUB_APP is not None else row.app()
    if row is not None and app is not None:
        _judged(app.app_id, app.private_key, row.fingerprint, app.repository, None)
    return state()


def unlink() -> GitHubOut:
    """Forget the App and its key here. On GitHub it stays."""
    with transaction.atomic():
        _free_to_change(None)
        GitHubLink.objects.all().delete()
    return state()


# ── A new App, by GitHub's manifest flow (S8) ──


def _is_organization(owner: str) -> bool:
    """Whether the owner is an organization; asked without signing in, as anyone may."""
    url = f"{settings.CODE_GITHUB_API_URL}/users/{owner}"
    try:
        answer = requests.get(url, timeout=TIMEOUT)
        if answer.status_code == 404:
            raise NotTheApp(f"GitHub knows no {owner}.")
        answer.raise_for_status()
        return bool(answer.json()["type"] == "Organization")
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        raise GitHubError(
            f"GitHub could not say who {owner} is ({type(error).__name__})."
        ) from error


def begin(repository: str, session: SessionBase) -> NewAppOut:
    """The form the browser sends to GitHub, with everything filled in."""
    where = _repository(repository)
    _free_to_change(where)
    owner = where.split("/")[0]
    at = f"organizations/{owner}/settings" if _is_organization(owner) else "settings"
    token = random.token_urlsafe(32)
    session[SESSION_KEY] = {"token": token, "repository": where}
    page = f"{settings.CODE_WEB_ORIGIN}/studio/settings"
    manifest = {
        # A name is one of a kind on all of GitHub; the person may change it there.
        "name": f"Comeni Studio {random.token_hex(3)}",
        "url": settings.CODE_WEB_ORIGIN,
        "redirect_url": page,
        "setup_url": f"{page}?installed=1",
        "public": False,
        "default_permissions": NEEDS,
        "default_events": [],
    }
    return NewAppOut(action=f"{_html()}/{at}/apps/new?state={token}", manifest=json.dumps(manifest))


def made(code: str, given: str, session: SessionBase, *, by: User) -> GitHubOut:
    """Trade the code GitHub sent the person back with, once, for the App and its key."""
    kept = session.pop(SESSION_KEY, None)
    if kept is None or not random.compare_digest(kept["token"].encode(), given.encode()):
        raise NotStartedHere()
    if _CODE.fullmatch(code) is None:
        raise NotStartedHere()
    _free_to_change(kept["repository"])
    url = f"{settings.CODE_GITHUB_API_URL}/app-manifests/{code}/conversions"
    try:
        answer = requests.post(url, timeout=TIMEOUT)
        if answer.status_code in (404, 422):
            raise NotStartedHere()
        answer.raise_for_status()
        said = answer.json()
        app_id, pem = str(said["id"]), str(said["pem"])
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        raise GitHubError(
            f"GitHub did not hand over the new App ({type(error).__name__})."
        ) from error
    text, fingerprint = _key(pem)
    _judged(app_id, text, fingerprint, kept["repository"], by)
    return state()
