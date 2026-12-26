# 2026-12-22 · The refactor, part 9: jobs

Branch `refactor/jobs`, stacked on `refactor/kits` (#582). [Spec](../../superpowers/specs/2026-12-22-refactor-jobs-design.md),
[plan](../../superpowers/plans/2026-12-22-refactor-jobs.md).

## Done

- **`code_api.jobs`**: one `Job` per model run (queued, running, succeeded, refused, failed, stuck, cancelled), its
  kinds (each naming the site it calls), and one lifecycle: start, claim once, finish only from running, cancel.
  **Stuck is one rule**: an unfinished job past its deadline, read at once (`state_now`, `going` as a query) and
  written by a beat task each minute. Old jobs nothing points to are pruned after 30 days; `AICall.job` keeps the cost.
- **Every model run is a job**: a drafting proposal, a skeleton import, a bundle's connecting text (a retry is a new
  job), a reviewer's rewrite and an assistant turn (both inline, finished in the request, failed when the call
  raises), a request's grouping. Each subject points to its job and keeps its own facts (a proposal's outcome, a
  bundle written by hand). The ten call sites stay (invariant 7).
- **Studio's words are unchanged**: each subject's `state` is worked out from its job; `openapi.json` did not change.
- **Gone**: `expire()` and its beat entry, two `STUCK` constants and two read-time stuck rules, the run fields of
  five tables. A guard, `tests/guards/test_one_stuck_rule.py`, watched failing on the tree before (20 lines).
- **Migrations keep the rows**: each subject gets a job from its old fields. A test runs them backwards and forwards
  over rows in every old state; it found that Postgres refuses the data step and the alteration in one transaction,
  so each migration runs its steps apart.

## Decisions made, and why

- **A domain fact stays with its subject**: a proposal's outcome and the call its candidate came from, a bundle
  written by hand. Only the run moved.
- **A request never grouped reads unavailable** at once, where it read pending for two minutes: that reading was a
  second time rule outside `jobs/`.
- **A rewrite's job is pointed to by nothing**: done when the request returns; its call keeps its cost.

## The final review, and what it fixed

- **A late answer could bring back a stuck job** in the minute before the beat wrote it: a run now finishes only
  while `state_now` says running, the rule `claim` uses.
- **Every list fetches its subjects' jobs** with them (proposals, skeletons, the request queue, the tracks queue,
  Explore, a session's turns); a test holds their query counts flat as rows grow.
- **A dead assistant turn is not replayed** to the model as an empty reply.
- Migrations: an unfinished proposal gets no `finished_at`; each data step has its own transaction.
- Grouping waits two minutes before it reads stuck, as before part 9.
- **Words that did change**: a turn left running before part 9 reads failed (it read running forever).
- **The deferred minors (#583), fixed in the same branch**: a late assistant answer is not kept; a run's bound grows
  with its site's timeout (`gateway.time_for`, a kind's `calls`); asking to group again cancels the queued job; a
  grouping whose request changed reads unavailable; every foreign key to a job names its way back, which prune needs.

## Left for later parts

- The web's words for a run could become the job's states (part 11). The proposal and turn migrations are not in the
  migration test (they need drafts); the skeleton, bundle and request ones are.

Next: part 10, the Studio split.
