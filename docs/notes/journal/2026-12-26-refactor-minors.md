# 2026-12-26 · The refactor: every deferred minor

Branch `refactor/minors`, stacked on `refactor/web` (#588). The operator asked for every minor the final reviews
of parts 8 to 11 deferred to be fixed, in one pull request. Issues: #581 (part 8), #589 (parts 10 and 11); part 9's
(#583) were fixed in #584.

## Done

- **Part 8 (#581)**: a figure kit is one Studio record, `STUDIO_KITS` (its tasks' words, sheets, what it computed and
  its Checks sentence), so a kit left out does not compile for any of them. The composer's fake server finds what
  code-figures finds: `served.json`'s drawn cases carry `figure_findings`, and the TypeScript flow check is gone.
- **Part 11 (#589)**: placement builds the route's graph once per question.
- **Part 10 (#589)**:
  - **Services take rows and return domain values**, held by a new guard
    (`tests/guards/test_service_values.py`; on the tree before it named 19, then 1 more for an exported schema).
    `requests.locked` returns a batch's rows locked in key order; decide, set_region, regroup, send_skeleton and the
    assignments take rows; `tracks` review, rewrite and publish take the bundle; the assistant's sessions are
    resolved by `session_of` and answered by `assist/api.py`. `EvidenceRefusedOut` moved to `learning/schemas.py`.
  - **No switch on a boolean**: `_reviewed` always logs and `_restored` writes what nobody acted on; `_proposal` reads
    and `_held_proposal` locks.
  - **No work twice**: a move logs `Look.number`, one small query unless the history is read; `moving_all` gives the
    caller's drafts their state from the locked rows; the assistant's list counts turns in its query, and a
    session's turns read their prefetched actions.
  - **`moving_all` refuses a draft that is gone**, and **two callers of `mark_landed` at once** land a landing once:
    it locks the landing before reading its entries (a two-thread test).
  - **The write guard sees plain row locks and threads**. It then found two locks of another app's rows (an
    assistant turn's draft, a bundle's job, through `select_related`); both lock only their own row now.

## Visible changes

None to a learner or in Studio. Two answers change: sending a skeleton that does not exist is 404 (as reading one
is, was 409), and a request, bundle or session that does not exist is refused as missing before anything else.

## Checks

ruff, mypy, Django's checks, migrations, 2,467 pytest, web lint, typecheck, 1,275 vitest, build, the stack check;
`openapi.json` unchanged.

## Left for later

- Compact the journal once parts 7 to 11 and this are merged, so `now.md` does not describe unmerged work.
- The second audit, with the operator.
