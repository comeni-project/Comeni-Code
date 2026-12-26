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

## The final reviews

Two fresh reviews ran once the usage limit reset: one of part 11 (#588), one of this branch. Neither found anything
Critical. Each Important finding and minor is fixed here, test-first:

- **Part 11**: every field says its hint and errors to its control (`MarkdownField` takes them, ProblemForm's findings
  are passed as errors, `TypedInput` takes its field's ids, `useWired` keeps a caller's description); one graph per
  answer (`RouteGraph.ofRoute` and `ofTopics` keep what they built); Explore narrows once, keeps each track's standing
  across keystrokes and asks a topic's links only when it is open; only the chosen tab names a panel; the control
  guard exempts a control where it is written (`own control: why`), and sees braces, queues and `neededBy`.
- **This branch**: `guarding()` adds its guard once and takes it off every connection it touched; a decision's merge
  target is one resolver, `requests.merge_target`; tracks review and publish and skeleton send take a row locked in
  the route (`tracks.held`, `requests.held_skeleton`), and a rewrite or an assistant turn locks in its own short
  transaction, the model asked with no lock held; `send_turn` locks only its owner's session; the service guard sees
  `*args`, `async def` and an export it cannot read, scopes its keys to the functions that take them, and has a
  planted test; each kit's starter is in `served.json` with what code-figures finds of it.

One suggestion was declined: a default tab id from `useId()`, since `TabPanel` names its tab by the id both share.

## Visible changes

None to a learner or in Studio. What the API answers changes in four ways:

- Sending a skeleton that does not exist is 404 (as reading one is; it was 409). The routes that can now answer 404
  say so (grouping, skeleton send, a bundle's review and publish).
- A request, bundle or session that does not exist is refused as missing before anything else.
- A merge naming a request there is not is refused before its other checks; a decision that is not a merge ignores
  any target it names (a decline naming one was refused for a while on this branch).
- An assignment resolves its assignee first: a stale version with an inactive assignee says "Assign an active
  author…" rather than "reload first".

## Checks

ruff, mypy, Django's checks, migrations, pytest, web lint, typecheck, vitest, build, the stack check (counts in the
pull request); `openapi.json` gains the four 404s.

## Left for later

- Compact the journal once parts 7 to 11 and this are merged, so `now.md` does not describe unmerged work.
- The second audit, with the operator.
