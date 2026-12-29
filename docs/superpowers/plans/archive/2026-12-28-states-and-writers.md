# States and writers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Requests and connecting texts change state only through a table of moves; every state is a choice
with one label; the guards read both.

**Architecture:** Each of `requests/_moves.py` and `tracks/_moves.py` holds a `MOVES` table and the one writer,
shaped like `drafts/_moves.py`. States become `TextChoices` on their models, and the derived words become
`Literal`s. Labels sit on the choices and reach the web through `x-vocabulary`.

**Tech Stack:** Django 6 + Ninja, pytest; React/TypeScript 7, vitest.

**Spec:** `docs/superpowers/specs/archive/2026-12-28-states-and-writers-design.md` (approved 2026-12-28).

## Global Constraints

- Every refusal keeps its sentence and its order. The one exception is S3's 422 for an unknown queue state.
- On pages, only "Draft" → "Open" changes. A page that shows a raw state word (`{active.state}`) keeps showing
  the word; labels replace only the tables that labelled states before (a ruling: a label is what a label table
  said, and a raw word printed in a meta line is a value).
- The review history's rows don't change.
- Adding `choices` must not alter any column. `makemigrations` makes the migrations, which are committed.

## Review Focus

- A request merged into a target whose state isn't live keeps CA `NotAMergeTarget`.
- A resume on a request that isn't snoozed keeps "That action is not available in this state."
- A rewrite that fails with no text goes back to `pending`, and with text to `ready`, logging nothing.
- The queue with no `state` still lists every state its view asks for.
- A draft whose state has no label (should one be added) fails to compile in the web.

---

### Task 1: Choices and their types

**Files:** `requests/models.py`, `tracks/models.py`, `assist/models.py`, the migrations, `requests/api.py`,
`tracks/api.py`, `assist/schemas.py`, `openapi.json`, `schema.ts`.
**Produces:** `ContentRequest.State`, `ContentRequest.Type`, `RequestDecision.Action`, `ConnectingText.State`,
`ConnectingText.Origin`, `TextReviewEvent.Action`, `DraftProposal.Outcome`, and the Literals `Stage`, `Grouping`
and `JobWord`.

- [ ] Test (`apps/api/tests/test_states_typed.py`):
  - `openapi.json`'s schemas give request state, stage, text state and decision action as an `enum`;
  - `GET /api/studio/requests?state=bogus` → 422.
- [ ] Run: both fail.
- [ ] Add the choices, labels included (`REQUESTED = "requested", "Needs triage"`; the other request states'
  labels are today's tab words). Type the schema fields and the queue's `state: ContentRequest.State | None`.
  Replace every bare state string in `requests/`, `tracks/` and `assist/` with its member. Run `makemigrations`.
- [ ] Run the API tests, regenerate `openapi.json` and the types. Commit.

### Task 2: The requests' moves

**Files:** create `requests/_moves.py`; modify `_decisions.py`, `_implementing.py`, `services.py` and
`tests/guards/apps.py` (WRITERS). Test: `apps/api/tests/test_request_moves.py`.
**Produces:** `MOVES: dict[RequestDecision.Action, RequestMove]`; `Change` (merged_node_id, merged_request,
snoozed_until, assignee, reviewer, draft, region, each `UNSET` by default);
`decided(item, action, *, by, reason="", change=Change(), logged=None) -> None`; `LIVE`.

- [ ] Test:
  - for each move, a request in a state outside `starts` is refused with the move's refusal (today's sentence);
  - `Change` has no `state` field;
  - a `decided` keeps the state when `leaves is None`, and logs before and after.
- [ ] Run: fails (no module).
- [ ] Build the table from today's checks. `decide`, `set_region`, `assign_*` and `start` call `decided`, and
  their own state sets go.
- [ ] Run the requests tests. Commit.

### Task 3: The connecting texts' moves

**Files:** create `tracks/_moves.py`; modify `_texts.py`; delete `_writing.py`'s writers (keep `_generated`, which
calls `moved`); update WRITERS and LOGS. Test: `apps/api/tests/test_text_moves.py`.
**Produces:** `MOVES: dict[TextMove name, TextMove(starts, leaves, logs)]`;
`moved(item, action, change: TextChange, *, by=None, note="") -> None`. `TextChange` holds text, origin and flags.
`unrewritten`'s `leaves` reads the text (`ready` with text, else `pending`).

- [ ] Test:
  - `generated` and `unrewritten` add no event;
  - `approve` from `pending` is refused with "Write or generate text before approving.";
  - each logging move bumps the version once.
- [ ] Run: fails.
- [ ] Build it, and route `review`, `rewrite` and `_generated` through `moved`.
- [ ] Run the tracks tests. Commit.

### Task 4: Labels to the web

**Files:** `code_api/vocabulary.py`, `scripts/generate-api-types.ts`, `vocabulary.ts`, `workbench/Header.tsx`,
`drafts/DraftsTable.tsx`, `requests/RequestsPage.tsx` and `implementing/ImplementingPage.tsx`.
**Produces:** `x-vocabulary.labels`, which renders as
`export const LABELS = {...} as const satisfies { DraftState: Record<DraftState, string>; ... }`, plus the lists
`REQUEST_STATES`, `STAGES` and `TEXT_STATES`.

- [ ] Test:
  - `schema.test.ts`'s generator test is extended to labels;
  - `Header.test.tsx` checks an open draft reads "Open";
  - the requests page's tabs still read "Needs triage", "snoozed" and so on.
- [ ] Run: fails.
- [ ] Build: the pages take their lists and labels from `vocabulary.ts`, and the `includes` sets use typed
  unions.
- [ ] Run lint, typecheck and vitest. Commit.

### Task 5: The guards

**Files:** `tests/guards/test_one_home.py`, `tests/guards/apps.py` and its test.

- [ ] Test (planted):
  - a dict literal `{"state": "x"}` passed to `save`/`update`/`create`, or `**changes` holding it, outside the
    writer, is found;
  - LISTS holds `ContentRequest.State` without being written out by hand.
- [ ] Run against the planted cases (and the old `_texts.py`, from `git show`): fails.
- [ ] Build: LISTS gathers every `TextChoices` under `code_api` (through Django's app registry). The writers check
  reads `ast.Dict` keys and `**` into those calls.
- [ ] Run the guards. Commit.

### Task 6: Finish

- [ ] The journal entry, CLAUDE.md's layout line if it changed, and the full CI commands, including the stack
  check.
- [ ] A fresh reviewer, its findings fixed test-first, then push and open the PR (base `refactor/answer-kinds`).
