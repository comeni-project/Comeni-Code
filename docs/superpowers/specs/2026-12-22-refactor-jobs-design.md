# The refactor, part 9: jobs

**Status: agreed with the operator, 2026-12-22** (one `Job` table; the ten call sites stay; *"go ahead and
write the spec, plan and implement"*). Part 9 of [one representation](2026-12-20-one-representation-design.md)
(N3: *"Jobs that call a model share one `Job` record and one set of states, in place of five"*). Sections are J.

**Done when** there is one state machine and one rule for *stuck*, and every model run is a `Job`.

## J1 · What is wrong today

Six models each keep a run's state beside their own:

| Model | Run states it writes | Stuck |
|---|---|---|
| `DraftProposal` | queued, running, ready, refused, failed | a deadline, or 5 min queued (`expire()`, beat every 60 s) |
| `SkeletonImport` | queued, running, ready, refused, failed | 6 min, worked out on read |
| `RouteBundle` | queued, running, ready, refused, failed; a retry after 15 min | 2 min, worked out on read |
| `AssistantTurn` | running, ready, refused | none |
| `ContentRequest.grouping_state` | pending, running, ready, unavailable | none |

Each has its own `code`, `detail`, `call`, `started_at` and `deadline_at`, its own words (`queued` and `pending`
mean the same) and its own idea of stuck, in four places.

## J2 · What others do

From [the study](../../notes/research/2026-12-22-cms-patterns.md): Django 6.0's tasks have four states (ready,
running, failed, successful) and no word for cancelled or for a worker that stopped reporting; Payload keeps a job as
a row with its status, retries and error. Taken: one row per run, Django's states plus **refused**, **stuck** and
**cancelled**, the error on the row. Not taken: a workflow engine (Code's jobs are one or two calls of seconds).

## J3 · The ten call sites stay

`ai/sites.py`'s sites are the product's unit of review, routing, caps and cost (invariant 7): they do not merge. A
job **kind** names the site it calls; a job may make several calls (drafting calls `page-drafting`, then the judge
at `block-evaluation`), so **`AICall` gains `job`**, and a run's cost is its calls'. A call answered inside a
learner's request (goal suggestions) is not a job.

## J4 · `Job`

A new app, `code_api.jobs` (Studio and the AI app both use it; part 10 splits Studio).

```python
class Job(models.Model):
    class State(models.TextChoices):
        QUEUED = "queued"  # asked for; a worker has not taken it
        RUNNING = "running"  # a worker took it
        SUCCEEDED = "succeeded"  # it answered, and its answer is stored with its subject
        REFUSED = "refused"  # it ran and the answer cannot be used: the model or a check said no
        FAILED = "failed"  # it could not run, or raised
        STUCK = "stuck"  # past its deadline: no worker finished it
        CANCELLED = "cancelled"  # a person stopped it

    (
        public_id,
        kind,
        state,
        code,
        detail,
        attempt,
        requested_by,
    )
    created_at, started_at, deadline_at, finished_at
```

- **Kinds are declared once** (`jobs/kinds.py`): `Kind(name, site, waits, runs, background)`: how long it may wait
  for a worker and how long it may run. `ai-drafting`, `skeleton`, `connecting-text`, `assistant-turn`,
  `request-grouping`. A kind's site must be in `SITES` (a test).
- **One state machine** (`jobs/lifecycle.py`): `start(kind, by) -> Job` (queued, its deadline `created + waits`);
  `claim(job) -> bool` (queued → running under the row lock, deadline `started + runs`; false if it was not queued,
  so a cancelled or stuck job is never run); `finish(job, state, code="", detail="")` (only from running, to
  succeeded, refused or failed); `cancel(job)` (from queued or running); `state_now(job)`: **stuck** whenever an
  unfinished job is past its deadline, the one rule, used by reads (which never write) and by a beat task,
  `mark_stuck`, that writes it every 60 s.
- **Domain rows point to their job** (`job = ForeignKey(Job, PROTECT)`), never the job to its subject, so the database
  checks every link. A retry is a **new job** (`attempt` + 1) the subject points to; the old one stays.
- **Retention**: a beat task deletes jobs no subject points to (superseded attempts) after 30 days; `AICall.job` is
  `SET_NULL`, so the cost history stays.

## J5 · The six move over

Each drops its own run fields (`state` where it was the run's, `code`, `detail`, `call`, `started_at`, `deadline_at`,
`grouping_state`, `grouping_started_at`, `queued_at`) for `job`, and keeps its domain state: a proposal is still
accepted or discarded, a connecting text pending or ready, a request requested or declined.

**The API keeps its words.** Each subject's `state` in the API is computed from its job (and its domain state), in
one function per subject, so the web does not change: a proposal reads `ready` for a succeeded job, `failed` for a
stuck one, as today. *Rejected:* sending the job's states to the web now — six screens' words would change for no
one's benefit; part 11 may align them.

- **Drafting**: `expire()` and its beat entry go (the job's deadline and `mark_stuck` do it). Discarding a proposal
  whose job is unfinished cancels it.
- **Skeletons, connecting text**: their read-time stuck rules (`STUCK` in two files) go; `RETRY` stays (a domain
  rule: when to ask again), and a retry starts a new job.
- **The assistant** runs inline in its request: its job is claimed and finished in the same request
  (`background=False`), so an unanswered turn is stuck, not running forever.
- **Request grouping**: `grouping_state` goes.

Landing is not a model call and keeps its own states (N3 names jobs that call a model).

## J6 · Tests and guards

- The state machine: every transition allowed and every other refused; `claim` is once; a cancelled job is never run.
- One stuck rule: a test over every kind, and a guard that no module but `jobs/` compares a time with a deadline or
  writes `stuck` (`tests/guards/test_one_stuck_rule.py`), watched failing on the tree before.
- Each feature's existing tests stay green with their API words unchanged; `AICall.job` is set for every background
  call.
- Fresh migrations are not needed: a migration moves each subject to a job (the local database holds few rows; a
  data migration creates one job per row, its state from the old fields).

## J7 · Not in this part

No new AI site, no change to what any screen says, no workflow engine, no Celery replacement. Landing's states stay.
