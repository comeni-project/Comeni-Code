# 2026-12-03: M7's protocol findings decided and built

## Where things stand

- **#505, #506 and #507 are decided** (operator, 2026-12-03). Each has a decision comment and the
  `decided` label. They are built on `feat/m7-decisions`, stacked on `fix/m7-review` (#518).
- **The operator's rule for invariants:** one written before the building may be changed or
  removed when it is stale and the product is better without it. This session amended invariant 8.
  Invariant 9 stands.
- **Checks:** with CI's `env:`, `uv run pytest` passes (2,046). `npm test` passes (984). `ruff`,
  `mypy`, `biome` and `tsc` are clean, and Django's checks find no missing migration.

## What changed

- `da4b0df`: the spec `2026-12-03-m7-review-decisions-design.md` (D1–D3), invariant 8 in
  `CLAUDE.md`, and pointers in W9, M7.4 and M7.2.
- `a474be1`, D1/D2:
  - A connecting-text bundle is keyed on goals alone and snapshots the full route with nothing
    known.
  - `POST /api/routes/text` refuses `known`.
  - `RouteWords` takes the page's stops and shows only the bridges between its own consecutive
    stops.
- `7ed46a7`, D3:
  - `code_api/studio/titles.py`: the v2 key.
  - The key is unique only among requests that are not declined; `ContentRequest.earlier` links
    the declined request.
  - S7 says *Asked before and declined: …*.
  - Migration `0021` recomputes keys, with a migration test watched failing without the step.
  - The OpenAPI and web schema changes of D1 landed in this commit too.

## Decisions made, and why

- **#506 is the issue's option (b), not (a).** Studio-only generation would leave every unreviewed
  route without text. The real defect was `known` in the fingerprint: a model call per learner per
  step of progress, with reviewed text never matching. Shared bundles fix both.
- **#507 needed no invariant change once (b) was chosen**, because bundles hold no learner's state.
- **The v2 key drops apostrophes but turns other punctuation into spaces**, so "don't" and "dont"
  match. Word sorting and stemming were rejected: distinct questions would merge, and fuzzy
  grouping is the model's advisory job.
- **Old bundles become stale.** Their digest included `known`, so S9 flags them and the next page
  view makes a fresh one. There is no data migration, because nothing is live yet.

## What is next

1. The operator merges #518, then this PR, retargeted to `main` first (the stacked-PR trap in
   `now.md`).
2. Close the finished parents (#445, #466–#475, #481, #496) and handle the dependabot PRs.
3. M8's parts list, for approval.
4. At the walkthrough: S7's new *asked before* line and the route page's filtered bridges have no
   board yet. Compare them on the canvas.
