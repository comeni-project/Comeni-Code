"""Landing (M4.6 spec, M4L.3–M4L.4): a batch of approved drafts, as one commit and one pull
request on the content repository, opened by the GitHub App.

`start` runs in the request: it checks the batch against the index and queues it. The worker's
steps, the poller and closing follow (`run`, `watch`, `close`). A draft is in at most one live
landing, which Postgres holds, so landings need no lock and run on any worker.
"""

import logging
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from allauth.socialaccount.models import SocialAccount
from celery import shared_task
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.utils import timezone

from code_api.accounts.services import User
from code_api.content import services as content
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, DraftEvent, Revision
from code_api.errors import DomainError
from code_api.landing import _github
from code_api.landing._follow import GitHubSource, follow, follow_main
from code_api.landing._github import GitHub, GitHubError, Pull
from code_api.landing.models import Landing, LandingDraft
from code_api.site import authoring
from code_schema import Problem
from code_schema.files import IMAGE_FOLDER, NODE_FILE, PROVENANCE_FILE, TEXTS


class NotConfigured(DomainError):
    """The GitHub App's settings are not set (M4L.4)."""

    code, status = "CA0301", 503
    says = "GitHub is not connected: an operator connects it on the Settings page."


class NotApproved(DomainError):
    code = "CA0302"

    def __init__(self, draft: Draft) -> None:
        super().__init__(f"{draft.node_id}'s draft is {draft.state}; only approved drafts land.")


class AlreadyLanding(DomainError):
    code = "CA0303"

    def __init__(self, draft: Draft, held: Landing) -> None:
        super().__init__(f"{draft.node_id} is already in landing {held.public_id} ({held.state}).")
        self.landing = held


class EmptyBatch(DomainError):
    code, status = "CA0304", 422
    says = "Pick at least one approved draft."


class BatchFails(DomainError):
    code, status = "CA0305", 422
    says = "The batch does not validate in place."


class NotFailed(DomainError):
    code = "CA0309"

    def __init__(self, state: str) -> None:
        super().__init__(
            f"This landing is {state}; only a failed one is closed, or an open one "
            "whose repository is not connected."
        )
        self.was = state  # the state it was in


class NoSuchLanding(DomainError):
    code, status = "CA0310", 404
    says = "No landing has this id."


class NeedsDrafts(DomainError):
    """The batch links to a live draft of a new node it does not carry (M6.1 spec, M6LD.3)."""

    code, status = "CA0312", 422
    says = "The batch needs drafts it does not carry."


def get(public_id: UUID) -> Landing:
    found = Landing.objects.filter(public_id=public_id).first()
    if found is None:
        raise NoSuchLanding()
    return found


_VERBS = {"needs": "needs", "goes-deeper": "goes deeper to", "related": "is related to"}


def _missing(seen: list[drafts.Look]) -> list[Problem]:
    """One CA0312 per link from a batch draft to a live draft of a new node left out of the batch,
    worded by where that draft is: in a landing, approved, or not yet approved."""
    indexed, standing = drafts.indexed_ids(), seen[0].overlay.live
    carried = {look.draft.node_id for look in seen}
    holding = live([draft for draft, _ in standing.values()])
    found: list[Problem] = []
    for look in seen:
        draft, node = look.draft, look.node
        if node is None:
            continue  # its own problems refuse it in the in-place check
        lines = drafts.link_lines(node, look.folder)
        for kind, target in drafts.unlanded_links(node, indexed, standing):
            if target in carried:
                continue
            needed = standing[target][0]
            said = f"{draft.node_id} {_VERBS[kind]} {target}"
            held = holding.get(needed.pk)
            if held is not None:
                message = (
                    f"{said}, which is landing in {held.public_id}: land this after it merges."
                )
            elif needed.state == Draft.State.APPROVED:
                message = f"{said}: tick it too."
            else:
                message = f"{said}, which is not approved yet."
            found.append(
                Problem(
                    file=f"{look.folder}/{NODE_FILE}",
                    field=kind,
                    line=lines.get((kind, target)),
                    code="CA0312",
                    message=message,
                )
            )
    return found


def start(batch: list[Draft], *, by: User) -> Landing:
    """A landing of `batch`, the drafts once each in order (the route resolves their ids)."""
    where = _github.repository()
    if where is None:
        raise NotConfigured()
    if not batch:
        raise EmptyBatch()
    holding = live(batch)
    for draft in batch:
        if draft.state != Draft.State.APPROVED:
            raise NotApproved(draft)
        if draft.pk in holding:
            raise AlreadyLanding(draft, holding[draft.pk])
    seen = list(drafts.looks(batch).values())  # each draft read once, for both checks
    if missing := _missing(seen):
        raise NeedsDrafts(problems=missing)
    errors = [problem for problem in drafts.in_place(seen) if problem.refuses]
    if errors:
        raise BatchFails(problems=errors)
    try:
        with transaction.atomic():
            made = Landing.objects.create(started_by=by, repository=where)
            for draft in batch:
                locked = drafts.lock(draft)
                if locked.state != Draft.State.APPROVED:  # sent back since it was read
                    raise NotApproved(locked)
                LandingDraft.objects.create(
                    landing=made, draft=locked, revision=drafts.latest(locked).number
                )
            transaction.on_commit(lambda: _queue(made), robust=True)  # beat runs a lost one
    except IntegrityError:
        # Another landing took one of these drafts between the check and the insert.
        holding = live(batch)
        for draft in batch:
            if draft.pk in holding:
                raise AlreadyLanding(draft, holding[draft.pk]) from None
        raise
    return made


def _queue(made: Landing) -> None:
    land.delay(str(made.public_id))


DROPPED_CHANGED = "CA0306"
DROPPED_EXISTS = "CA0307"
GITHUB_FAILED = "CA0311"


def person(user: User | None) -> str:
    """How a pull request names someone (M4L.4): `@login` where a GitHub account is linked,
    else the display name. Never an email: the content repository is public."""
    if user is None:
        return "a former member"
    account = SocialAccount.objects.filter(user=user, provider="github").first()
    login = None if account is None else account.extra_data.get("login")
    if login:
        return f"@{login}"
    return user.name.strip() or "a team member"


class Unreadable(Exception):
    """The index cannot be brought to main's head, so no draft can be compared with it."""


def _at_head(client: GitHub) -> tuple[str, content.LiveIndex]:
    """main's head, and the index of exactly that commit: a landing compares its drafts with it,
    and writes to the folders it names (self-hosting part 3, I6)."""
    for _ in range(3):  # main may move while it is read
        head = client.head()
        index = content.current()
        if (index.source, index.commit) != (GitHubSource.kind, head):
            follow(GitHubSource(client), wait=True)
            index = content.current()
        if (index.source, index.commit) == (GitHubSource.kind, head):
            return head, index
        if content.refused(head):
            break
    else:
        raise Unreadable("main kept moving while it was read. Land again.")
    last = content.latest()
    why = f": {last.problems[0]}" if last is not None and last.problems else ""
    raise Unreadable(f"main cannot be read at {head[:7]}{why}. Land again once it is mended.")


def _drop(entry: LandingDraft, code: str, reason: str) -> None:
    entry.live, entry.dropped_code, entry.dropped_reason = False, code, reason
    entry.save(update_fields=["live", "dropped_code", "dropped_reason"])


def _stale(draft: Draft, index: content.LiveIndex) -> tuple[str, str] | None:
    """Why this draft must not land on main as `index` read it, or None (M4L.3)."""
    if not draft.base_digest:  # a new node
        if index.taken(draft.node_id):
            return DROPPED_EXISTS, f"{draft.node_id} is a node's name on main already."
        return None
    now = index.digests.get(draft.node_id)
    if now == draft.base_digest:
        return None
    became = "changed on" if now is not None else "was removed from"
    return DROPPED_CHANGED, f"{draft.node_id} {became} main since this draft was opened."


def _files(entry: LandingDraft, index: content.LiveIndex) -> dict[str, str | bytes | None]:
    """The folder as it lands, by path; None for a file to remove. Revision 1 holds the node as the
    draft began, which is what main still has: a node that changed since is dropped. The folder is
    where `index`, main as this landing read it, has the node."""
    draft = entry.draft
    look = drafts.Look(draft).having(1, entry.revision)
    began, now = look.at(1), look.at(entry.revision)
    images = drafts.images_of(now)
    files: dict[str, str | bytes | None] = dict(now.texts)
    files |= dict.fromkeys(began.texts.keys() - now.texts.keys())
    for name in began.images.keys() | now.images.keys():
        if began.images.get(name) != now.images.get(name):
            files[f"{IMAGE_FOLDER}/{name}"] = images.get(name)
    folder = drafts.folder_of(draft, index)
    return {f"{folder}/{path}": data for path, data in files.items()}


def changes(first: Revision | None, last: Revision) -> list[tuple[str, str]]:
    """Which of `last`'s files differ from the draft's first revision, and how, as Land shows them
    (M4LS.1). Revision 1 holds the live node as the draft started from it; a new node has none, so
    all it carries is new. An image is compared by its sha256 (#358)."""

    def held(revision: Revision | None) -> dict[str, str]:
        if revision is None:
            return {}
        images = {f"{IMAGE_FOLDER}/{name}": sha for name, sha in revision.images.items()}
        return {**revision.texts, **images}

    before, now = held(first), held(last)
    top = [path for path in TEXTS if path in before or path in now]
    found: list[tuple[str, str]] = []
    for path in (*top, *sorted((before.keys() | now.keys()) - set(top))):
        was, is_now = before.get(path), now.get(path)
        if was != is_now:
            name = path if "/" in path else path.split(".")[0]
            found.append(
                (name, "new" if was is None else "removed" if is_now is None else "changed")
            )
    return found


@dataclass(frozen=True)
class Ready:
    """An approved draft no landing holds, as Land lists it (M4LS.1)."""

    draft: Draft
    folder: str
    revision: int
    region: str
    approval: DraftEvent
    files: list[tuple[str, str]]
    needs: list[str]  # the live drafts of new nodes its links name, in link order (M6LD.3)


def ready() -> list[Ready]:
    """Every approved draft no landing holds, in node order. Read from Postgres only, at the same
    cost for one draft as for many (part 10 spec, A4)."""
    held = LandingDraft.objects.filter(live=True).values("draft")
    names = {region.id: region.name for region in content.regions()}
    approved = list(drafts.in_state(Draft.State.APPROVED).exclude(pk__in=held).order_by("node_id"))
    seen = drafts.looks(approved, at=[1])  # the first revision, for what a draft changes
    approvals = drafts.last_events(approved, DraftEvent.Kind.APPROVED)
    indexed = drafts.indexed_ids()
    found: list[Ready] = []
    for draft in approved:
        look = seen[draft]
        last, node = look.revision, look.node
        first = look.at(1) if draft.base_digest else None
        region = "" if node is None else names.get(node.region, node.region)
        links = [] if node is None else drafts.unlanded_links(node, indexed, look.overlay.live)
        needs = list(dict.fromkeys(target for _, target in links))
        found.append(
            Ready(
                draft,
                look.folder,
                last.number,
                region,
                approvals[draft.pk],
                changes(first, last),
                needs,
            )
        )
    return found


def landed(made: Landing) -> bool:
    """Merged, and every draft it kept is in the index (M4.9c spec, M4LS.1). Reads its entries,
    which a list prefetches once (`listed`)."""
    if made.state != Landing.State.MERGED:
        return False
    kept = [entry for entry in made.batch_entries.all() if not entry.dropped_code]
    return all(entry.draft.state == Draft.State.LANDED for entry in kept)


def listed() -> list[Landing]:
    """Every landing, newest first, with its entries and their drafts in two queries."""
    entries = Prefetch(
        "batch_entries",
        queryset=LandingDraft.objects.select_related("draft").order_by("draft__node_id"),
    )
    return list(
        Landing.objects.select_related("started_by")
        .prefetch_related(entries)
        .order_by("-started_at", "-id")
    )


def live(of: list[Draft]) -> dict[int, Landing]:
    """The live landing each draft is in, by the draft's key: one query for all."""
    held = LandingDraft.objects.filter(draft__in=of, live=True).select_related("landing")
    return {entry.draft_id: entry.landing for entry in held}


def provenance(made: Landing, entries: list[LandingDraft]) -> str:
    """The pull request's body (M4L.4, W9): who stands behind each node, then the marker."""
    lines = [
        f"Landed from Comeni Code's Studio by {person(made.started_by)}.",
        "Each node below was drafted and reviewed in Studio (W9).",
        "",
    ]
    seen = drafts.looks([entry.draft for entry in entries])
    approvals = drafts.last_events(list(seen), DraftEvent.Kind.APPROVED)
    for entry in entries:
        draft, look = entry.draft, seen[entry.draft]
        revision = look.at(entry.revision)
        node = look.node_at(entry.revision)
        title = draft.node_id if node is None else node.title
        approval = approvals[draft.pk]
        drafted = ", ".join(person(user) for user in look.contributors) or "nobody"
        lines += [
            f"### {draft.node_id} — {title} ({'new' if not draft.base_digest else 'changed'})",
            "",
            f"- Drafted by {drafted}",
            f"- Approved by {person(approval.by)}, at revision {approval.revision}",
        ]
        if revision.provenance:
            lines.append(
                f"- AI provenance: {len(revision.provenance.items)} items; "
                f"public receipt in {PROVENANCE_FILE}"
            )
            lines.append(
                f"- Studio receipt: {settings.CODE_WEB_ORIGIN}/studio/drafts/{draft.public_id}"
            )
        if approval.answered is not None:
            lines.append(
                f"- Review: {approval.answered} questions answered, {approval.wrong or 0} wrong"
            )
        if approval.self_approved:
            lines.append(f"- **Self-approved**: {approval.reason}")
        lines.append("")
    lines.append(f"<!-- comeni-studio landing {made.public_id} -->")
    return "\n".join(lines) + "\n"


def _set(made: Landing, state: str, reason: str = "", **fields: object) -> None:
    """The one writer of a landing's state (part 10 spec, A4): its state, why, and the row fields
    that go with it (`pull_number`, `pull_url`, `merge_commit`, `main_head`)."""
    made.state, made.reason = state, reason
    for name, value in fields.items():
        setattr(made, name, value)
    made.save(update_fields=["state", "reason", *fields])


def may(made: Landing, *states: str) -> bool:
    """Whether the landing is in one of `states`: a worker's step that finds it is not does
    nothing, and says nothing."""
    return made.state in states


def _end(made: Landing, state: str, reason: str) -> Landing:
    """A landing that will not land: its drafts are free."""
    with transaction.atomic():
        _set(made, state, reason, main_head=made.main_head)
        made.batch_entries.filter(live=True).update(live=False)
    return made


def _ours(made: Landing) -> Landing | None:
    """The landing, locked, if it is still pending under this run's claim; None if the poller's
    recovery took it over meanwhile (the final review: a slow worker and recovery never both act).
    Call inside a transaction."""
    locked = Landing.objects.select_for_update().get(pk=made.pk)
    if locked.state != Landing.State.PENDING or locked.claimed_at != made.claimed_at:
        return None
    return locked


def _opened(made: Landing, pull: Pull, state: str, reason: str = "") -> Landing | None:
    """The pull request exists: the landing holds its drafts, and each draft's log says so. None,
    writing nothing, if the landing is no longer this run's."""
    with transaction.atomic():
        if _ours(made) is None:
            return None
        _set(made, state, reason, pull_number=pull.number, pull_url=pull.url)
        entries = list(made.batch_entries.filter(live=True).select_related("draft"))
        with drafts.moving_all([entry.draft for entry in entries], "land") as moves:
            revisions = {entry.draft_id: entry.revision for entry in entries}
            for move in moves:
                move.done(by=made.started_by, revision=revisions[move.draft.pk])
    return made


STUCK_AFTER = timedelta(minutes=10)  # a claimed landing this old was interrupted
log = logging.getLogger(__name__)


def _said(error: Exception) -> str:
    if isinstance(error, GitHubError):
        return str(error)
    return f"Studio stopped mid-landing ({type(error).__name__}: {error})."


def refuse_unconfigured(made: Landing) -> Landing:
    """A worker without the app's settings cannot land: say so rather than leave it pending."""
    with transaction.atomic():
        locked = Landing.objects.select_for_update().get(pk=made.pk)
        if locked.state != Landing.State.PENDING:
            return locked
        reason = "GitHub is not connected: an operator connects it on the Settings page."
        return _end(locked, Landing.State.REFUSED, reason)


def run(made: Landing, client: GitHub) -> Landing:
    """The worker's steps (#203). A short transaction claims the landing and names its branch;
    GitHub's calls run outside any transaction; every failure ends the landing in words. A
    landing claimed long ago was interrupted (a killed worker), and is recovered, not landed
    twice; one claimed moments ago belongs to the worker running it."""
    with transaction.atomic():
        locked = Landing.objects.select_for_update().get(pk=made.pk)
        if locked.state != Landing.State.PENDING:
            return locked
        claimed = locked.claimed_at
        if claimed is None:
            locked.branch = f"studio/landing-{locked.public_id.hex[:8]}"
            locked.claimed_at = timezone.now()
            locked.save(update_fields=["branch", "claimed_at"])
    if claimed is not None:
        if timezone.now() - claimed < STUCK_AFTER:
            return locked
        return _recover(locked, client, "Studio stopped mid-landing; it was found unfinished.")
    try:
        return _land(locked, client)
    except Exception as error:
        if not isinstance(error, GitHubError):
            log.exception("landing %s stopped", locked.public_id)
        return _recover(locked, client, _said(error))


def _recover(made: Landing, client: GitHub, reason: str) -> Landing:
    """After a failure: a pull request that exists holds its drafts (failed, for an operator to
    close); otherwise its branch, if any, is deleted and the landing refused. If GitHub cannot
    say, the landing stays pending and the poller asks again."""
    with transaction.atomic():
        locked = _ours(made)
        if locked is None:
            return Landing.objects.get(pk=made.pk)
        locked.claimed_at = timezone.now()  # a new claim: a late worker finds it gone
        locked.save(update_fields=["claimed_at"])
    made.claimed_at = locked.claimed_at
    try:
        pull = client.find_pull(made.branch)
        if pull is not None:
            return _opened(made, pull, Landing.State.FAILED, reason) or made
        try:
            client.delete_branch(made.branch)
        except GitHubError as error:
            if error.answered not in (404, 422):  # no such branch: nothing was left behind
                raise
    except GitHubError:
        log.warning("landing %s could not be recovered yet", made.public_id)
        return made
    return _end(made, Landing.State.REFUSED, reason)


def _land(made: Landing, client: GitHub) -> Landing:
    try:
        head, index = _at_head(client)
    except Unreadable as wrong:  # nothing was made, so there is nothing to recover
        return _end(made, Landing.State.REFUSED, str(wrong))
    made.main_head = head
    made.save(update_fields=["main_head"])
    entries = list(made.batch_entries.select_related("draft").order_by("draft__node_id"))
    for entry in entries:
        why = _stale(entry.draft, index)
        if why is not None:
            _drop(entry, *why)
    kept = [entry for entry in entries if entry.live]
    if not kept:
        return _end(made, Landing.State.REFUSED, "Nothing landed: every draft was dropped.")
    files: dict[str, str | bytes | None] = {}
    for entry in kept:
        files.update(_files(entry, index))
    ids = ", ".join(entry.draft.node_id for entry in kept)
    noun = "node" if len(kept) == 1 else "nodes"
    message = f"content: land {len(kept)} {noun} ({ids})"
    sha = client.commit(parent=head, files=files, message=message)
    with transaction.atomic():
        if _ours(made) is None:  # recovered while this worker was slow: write nothing
            return Landing.objects.get(pk=made.pk)
    client.branch(made.branch, sha)
    pull = client.open_pull(branch=made.branch, title=message, body=provenance(made, kept))
    if _opened(made, pull, Landing.State.OPEN) is None:
        # Recovered while this worker was slow: what it opened is not the landing's.
        try:
            client.close_pull(pull.number)
            client.delete_branch(made.branch)
        except GitHubError:
            log.warning("landing %s: could not close pull request %s", made.public_id, pull.number)
        return Landing.objects.get(pk=made.pk)
    try:
        client.auto_merge(pull)
    except GitHubError as error:
        # The pull request exists without auto-merge: failed, holding its drafts, until closed.
        _set(made, Landing.State.FAILED, str(error))
        return made
    made.auto_merge = True
    made.save(update_fields=["auto_merge"])
    return made


def _merged(locked: Landing, merge_commit: str) -> None:
    """Record a merge and ask the follower to look at main now (M4F.4)."""
    _set(locked, Landing.State.MERGED, merge_commit=merge_commit)
    transaction.on_commit(_follow_now, robust=True)  # a broker down is caught up by beat


def _follow_now() -> None:
    follow_main.delay()


def watch(made: Landing, client: GitHub) -> Landing:
    """The poller's step for one landing (M4L.4): merged, failed, open again, or closed."""
    with transaction.atomic():
        locked = Landing.objects.select_for_update().get(pk=made.pk)
        if not may(locked, Landing.State.OPEN, Landing.State.FAILED):
            return locked
        assert locked.pull_number is not None
        try:
            found = client.pull_state(locked.pull_number)
        except GitHubError:
            return locked  # GitHub is down; the next round asks again
        if found.merged:
            _merged(locked, found.merge_commit)
            return locked
        elif found.closed:
            return _end(locked, Landing.State.CLOSED, "The pull request was closed on GitHub.")
        elif found.conflict:
            _set(locked, Landing.State.FAILED, "The pull request conflicts with main.")
        elif found.failed:
            name, link = found.failed[0]
            _set(locked, Landing.State.FAILED, f"{name} failed: {link}")
        elif locked.auto_merge:
            _set(locked, Landing.State.OPEN)
        elif locked.state == Landing.State.FAILED:
            return locked  # no auto-merge: it stays failed until an operator closes it (#203)
        else:
            # Open without auto-merge (a worker stopped between the two): it would never merge.
            _set(locked, Landing.State.FAILED, "Auto-merge is not on for this pull request.")
        return locked


def _let_go(made: Landing) -> Landing:
    """Close a landing whose repository GitHub is not connected to: here only, or nothing could
    ever free its drafts. If its pull request merges after all, the drafts are found changed."""
    with transaction.atomic():
        locked = Landing.objects.select_for_update().get(pk=made.pk)
        if not may(locked, Landing.State.OPEN, Landing.State.FAILED):
            raise NotFailed(locked.state)
        where = locked.repository or "GitHub"
        reason = f"Closed here only, as {where} was not connected. Close its pull request there."
        return _end(locked, Landing.State.CLOSED, reason)


def close(made: Landing) -> Landing:
    """An operator closes a landing: on GitHub too, where it is connected."""
    client = _github.from_settings()
    if client is None or not _github.reaches(made.repository, _github.repository()):
        return _let_go(made)
    return close_there(made, client)


def close_there(made: Landing, client: GitHub) -> Landing:
    """An operator closes a failed landing: its pull request and branch go, its drafts are free.
    Its pull request is read first: one that merged since the last poll is recorded as merged and
    keeps its drafts (the final review)."""
    merged = False
    with transaction.atomic():
        locked = Landing.objects.select_for_update().get(pk=made.pk)
        if locked.state != Landing.State.FAILED:
            raise NotFailed(locked.state)
        assert locked.pull_number is not None
        found = client.pull_state(locked.pull_number)
        if found.merged:
            _merged(locked, found.merge_commit)
            merged = True
        else:
            if not found.closed:
                client.close_pull(locked.pull_number)
            try:
                client.delete_branch(locked.branch)
            except GitHubError as error:
                if error.answered not in (404, 422):  # already gone
                    raise
            _end(locked, Landing.State.CLOSED, locked.reason)
    if merged:
        raise NotFailed(Landing.State.MERGED)
    return locked


# ── Its worker tasks, beside the steps they run (part 10 spec, A3.4) ──


@shared_task(name="code_api.landing._batch.land")
def land(public_id: str) -> None:
    found = Landing.objects.filter(public_id=public_id).first()
    if found is None:
        return
    if not authoring():
        return  # it waits, as open ones do, until lessons are written here again (settings 3, L4)
    client = _github.from_settings()
    if client is None or not _github.reaches(found.repository, _github.repository()):
        refuse_unconfigured(found)
        return
    run(found, client)


@shared_task(name="code_api.landing._batch.watch_landings")
def watch_landings() -> None:
    client = _github.from_settings()
    if client is None:
        return
    now = _github.repository()
    for each in Landing.objects.filter(state__in=[Landing.State.OPEN, Landing.State.FAILED]):
        if not _github.reaches(each.repository, now):
            continue  # its number is another pull request here
        try:
            watch(each, client)
        except Exception:  # one landing's trouble never stops the round (the final review)
            log.exception("watching landing %s", each.public_id)
    # A landing lost in the queue (Celery acknowledges on delivery), or interrupted mid-run (#203).
    stuck = timezone.now() - STUCK_AFTER
    for each in Landing.objects.filter(state=Landing.State.PENDING, started_at__lt=stuck):
        if not _github.reaches(each.repository, now):
            refuse_unconfigured(each)
            continue
        try:
            run(each, client)
        except Exception:
            log.exception("running landing %s", each.public_id)
