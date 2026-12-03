# 2026-12-03: M7's review fixes

## Where things stand

- **PR #510 is merged** (M7 acceptance, the #499 fix, the compaction through 11-17).
- **M7's seven mechanical findings are fixed** on `fix/m7-review`: #500, #501, #502, #503, #504,
  #508, #509. With CI's `env:`, `uv run pytest` passes (2,041). `npm test` in `apps/web` passes
  (982). `ruff`, `mypy`, `biome` and `tsc` are clean.
- **Three protocol findings wait for the operator**: #505 (does a declined title decline every
  later asker?), #506 (connecting text is a model call made on a learner's page view, invariant 8)
  and #507 (S9 shows reviewers one learner's known nodes, invariant 9).
- **The local `.env` was remade from `.env.example`.** `.env.walk-aside`, an untracked copy of the
  example with no App key, is not the lost GitHub App key; #324 still needs it found or reissued.

## What changed

- `72d2d28`, API:
  - Connecting text records its `origin`. Its writer cannot approve it; an operator can, with a
    reason, logged as `self-approve`.
  - The intake bound is per person behind nginx and scoped per caller.
  - A failed bundle is asked again after 15 minutes, or at once on Refresh.
  - Stuck generations read as failed, and GETs never write.
  - A receipt's reason is the last decline's.
  - The request queue takes a fixed number of queries; Implementing ranks and pages in SQL.
  - `reads.routes` weaves many routes over one index load.
  - Migration `studio.0020`.
- `3292c53`, web:
  - Every M7 key, hook and invalidation is in `api/queries.ts`, guarded by
    `tests/repo/test_query_keys.py`.
  - Route text polls only while it is generated.
  - A person's unreviewed text is not labelled AI.

## Decisions made, and why

- **A text's writer is the last person whose edit produced it.** Text the model wrote, including a
  rewrite a reviewer asked for, may be approved by any reviewer: they asked, but did not draft it.
  The rejected alternative, treating whoever asked for a rewrite as its writer, would leave no
  approver for model text on a team of one reviewer.
- **The client address is the last `X-Forwarded-For` entry.** nginx appends what it saw, and
  `compose.yaml` publishes no API port. A `CODE_*` setting for trusted proxies was rejected until
  there is a second proxy.
- **Stale states are derived on read, never written by a GET** (`connecting.state`,
  `skeleton_api.state`, `request_api.grouping`). The next write (a retry, a regroup) acts on the
  derived state.
- **Retrying after 15 minutes bounds model calls per route** while #506 is open. Calling the model
  on every view of a failed route was rejected.
- **`eligible(bundle, route)` always takes the woven route.** Callers with one bundle pass
  `*connecting.woven([bundle])`. An optional "weave it yourself" argument was rejected as a special
  case.

## What is next

1. The operator reviews and merges `fix/m7-review`. The seven issues close citing its commits.
2. The operator decides #505, #506 and #507. #506 is first, because route text's shape (made
   ahead of time in Studio, or on a learner's view) changes #501's route-text scope and #502's
   retry.
3. Close the finished parents: #445 (M5), M5.2's #466–#475, #481 (M7) and #496. Then the
   dependabot PRs (#302, #514–#517).
4. M8's parts list in a new journal entry, for approval (R5).
