# The refactor, part 9: jobs — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.
> Steps use checkbox (`- [ ]`) syntax.

**Goal:** every model run is a `Job` with one state machine and one stuck rule; the six features move onto it and
their API words stay.

**Architecture:** a new Django app, `code_api.jobs` (`models.Job`, `kinds.py`, `lifecycle.py`, `tasks.py`). Each
subject row gains `job` and loses its run fields; one function per subject words its API state from the job. `AICall`
gains `job`, and `gateway.call(job=…)` sets it.

**Tech Stack:** Django, Django Ninja, Celery beat, Postgres.

**Spec:** `docs/superpowers/specs/2026-12-22-refactor-jobs-design.md` (J1–J7). Branch `refactor/jobs`, stacked on
`refactor/kits` (#582).

## Global Constraints

- The API's state words do not change (J5); the web does not change.
- The ten sites do not change (J3); every kind names one.
- Each migration keeps the operator's local rows: a data migration gives each existing subject a job from its old
  fields, then the old fields go.
- Commits `refactor(…): …`, ending `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A worker that dies mid-run: the job reads stuck at once (reads never write) and is written stuck within a minute.
2. A job cancelled while queued: a worker that then takes it does nothing.
3. A retry of connecting text: a new job, `attempt` + 1, the old one kept.
4. The assistant's turn that raises mid-call: its job is failed, not left running.
5. Migrating rows from every old state: each reads the same API word after as before.

---

### Task 1: the `jobs` app

**Files:** create `apps/api/src/code_api/jobs/{__init__,apps,models,kinds,lifecycle,tasks}.py`, its migration;
`config/settings.py` (`INSTALLED_APPS`, beat: `jobs-mark-stuck` every 60 s, `jobs-prune` daily); `ai/models.py`
(`AICall.job`, `SET_NULL`), `ai/gateway.py` (`call(..., job: Job | None = None)` sets it); `tests/guards/purity.py`
or app-dependency rules if they list apps. Test: `apps/api/tests/test_jobs.py`.

**Produces:** `Job` (J4); `Kind(name, site, waits: timedelta, runs: timedelta, background: bool)`, `KINDS`,
`kind(name)`; `start(kind: str, *, by: User | None, attempt: int = 1) -> Job`; `claim(job) -> bool`;
`finish(job, state: Job.State, code: str = "", detail: str = "") -> None`; `cancel(job) -> bool`;
`state_now(job) -> Job.State`; `mark_stuck() -> int`; `prune(days: int = 30) -> int`.

- [ ] Tests first: transitions (start → claim → finish each of succeeded/refused/failed; claim twice is false; finish
  from queued raises; cancel from queued and running; a cancelled job is not claimed); `state_now` is stuck past the
  deadline for queued and running, never for finished; `mark_stuck` writes it; `prune` deletes only unreferenced old
  jobs; every kind's site is in `SITES`; `gateway.call(job=…)` stores `AICall.job`. Run → fails.
- [ ] Implement; `makemigrations jobs ai`.
- [ ] Run the jobs tests, `manage.py check`, mypy. Commit `feat(jobs): one job record, one state machine, one stuck rule`.

### Task 2: drafting

**Files:** `studio/models.py` (`DraftProposal.job`; drop `state` run values, `call`, `code`, `detail`, `started_at`,
`deadline_at`; keep a domain `state` of `open`/`accepted`/`discarded`), migration with data step,
`studio/ai_drafting.py` (create → `start("ai-drafting")`, run → `claim`/`finish`, `_fail` → `finish`, discard →
`cancel`; `expire()` and `tasks.expire_ai_proposals` and its beat entry go), the schema's `state` word (one function
`proposal_state(proposal)`), and every reader of the old fields (`grep -rn "proposal.*\.state\|\.call\b"`).

- [ ] Tests first: a proposal's API word for each job state (queued, running, ready, refused, failed, stuck read as
  failed, accepted, discarded); discarding a running proposal cancels its job and the worker does nothing. Run → fails.
- [ ] Implement; the existing drafting tests pass unchanged in what they assert of the API.
- [ ] Commit `refactor(drafting): a proposal's run is a job`.

### Task 3: skeletons

**Files:** `SkeletonImport.job`, drop `code`, `started_at`, the run part of `state` (keep its domain word only where
one exists); `skeletons.py`, `skeleton_api.py` (`STUCK` and its read rule go; the API word from the job).

- [ ] Tests first: an import's API word for each job state; a stuck job reads failed with CA0603 as today. Run → fails.
- [ ] Implement; existing skeleton tests pass. Commit `refactor(skeletons): an import's run is a job`.

### Task 4: connecting text

**Files:** `RouteBundle.job`, drop `state`, `code`, `call`, `queued_at`, `started_at`; `connecting.py` (`STUCK` goes;
`RETRY` stays; a retry is `start(..., attempt=job.attempt + 1)`).

- [ ] Tests first: a retry makes a new job with attempt 2 and keeps the old; a stuck job reads failed; ready texts
  stay ready. Run → fails.
- [ ] Implement; existing connecting tests pass. Commit `refactor(connecting): a bundle's generation is a job`.

### Task 5: the assistant

**Files:** `AssistantTurn.job`, drop `code` and the run part of `state`; `assistant_chat.py` (claim and finish in the
request; an exception finishes the job failed before it propagates).

- [ ] Tests first: a turn whose call raises has a failed job and reads as today; a turn left unfinished reads stuck
  after its deadline, and a new turn is then allowed. Run → fails.
- [ ] Implement; existing assistant tests pass. Commit `refactor(assistant): a turn is a job`.

### Task 6: request grouping

**Files:** `ContentRequest.grouping_job` (nullable: a request may never be grouped), drop `grouping_state`,
`grouping_started_at`; `request_grouping.py`, the request API's grouping word.

- [ ] Tests first: the grouping word for each job state; no job reads as pending. Run → fails.
- [ ] Implement; existing request tests pass. Commit `refactor(requests): grouping is a job`.

### Task 7: the guard and the record

- [ ] `tests/guards/test_one_stuck_rule.py`: no module outside `code_api/jobs/` compares a time with a deadline-like
  bound for a model run (`STUCK`, `deadline_at`, `"stuck"`, `timedelta(minutes=` beside a run state); watched failing
  on `refactor/kits`. Landing's `STUCK_AFTER` is allowed (not a model run).
- [ ] Everything CI runs, the stack check included; a journal entry; `CLAUDE.md`'s layout.
- [ ] Commit `test(guards): one stuck rule; docs: part 9`.
