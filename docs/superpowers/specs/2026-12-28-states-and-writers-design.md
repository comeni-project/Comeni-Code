# States and writers (the second audit's part 4)

**Status: proposed, 2026-12-28.** Part 4 of #597, in the order decided on 2026-12-26 (1, 2, 4, 3, 5, 6, 7). The
audit: `docs/notes/research/2026-12-26-code-audit-2.md`, "States, writers and words". The query items #597's body
lists under 4 (the text review page, `Look`'s revisions, bulk verdicts, derived figures) are part 5's, as the audit
orders them; the issue is corrected to match.

## Why

A draft's state has one writer, a table of moves (part 10 spec, A4): each move names the states it starts from, the
state it leaves and what it logs. Requests and connecting texts have a writer but no table:

- **Any field.** `_decided(**fields)` and `_reviewed`/`_restored(fields)` set whatever they are given. Which state
  follows which is up to five callers, each with its own set of states (`{"requested", "snoozed"}` in four places).
- **No log.** `_restored` writes a state with no event, and the writers guard does not read dict keys or `**`, so a
  `{"state": …}` handed to a writer goes unseen.
- **Bare strings.** Request, text, decision, review-action and proposal states are strings in about a dozen places.
  The API's fields and the queue's `state` parameter are `str`, so `schema.ts` says `string` and the web writes the
  lists again (`RequestsPage`'s `STATES` and three `includes`, `ImplementingPage`'s `STAGES`).
- **Two labels.** A draft's states are labelled twice, and disagree: "Draft" on its page and "Open" in the drafts
  table.

**Done when:**
- a request's and a connecting text's state are each written only by a move from one table, and every move logs,
  or the table says it does not;
- every state is a `TextChoices` (stored) or a `Literal` (derived), and so is every field and parameter that
  carries one, so `schema.ts` has its union;
- each state's label is said once, on its choice, and reaches the web through `api/vocabulary.ts`;
- the one-home guard takes its lists from those choices instead of a hand-written copy;
- the writers guard sees a state handed in a dict or `**`.

## S1 · A moves table for requests

`requests/_moves.py`, beside drafts' own. `MOVES: dict[Action, RequestMove]`, where
`RequestMove(starts: frozenset[State], leaves: State | None, refusal: type[DomainError])` and `None` means the move
keeps the state (assign, assign a reviewer, region).

- **The moves:** accept, decline, merge, snooze, resume, start, assign, assign_review and region, with the starts
  that the callers check today.
- **`decided(item, action, *, by, reason="", change=Change(...))`** is the one writer. It refuses a state the move
  does not start from, with the move's own refusal (today's sentences, in today's order: the version check first).
  It writes the state the move leaves, a new version and the decision.
- **`Change`** is a frozen dataclass of the request fields a decision may set: merged node, merged request,
  snoozed until, assignee, reviewer, draft and region. It carries no `state`, so only the table sets one. The
  callers' state sets go.
- **Merge targets** stay a set, `LIVE`, of states (requested, snoozed, accepted, implementing), held beside the
  table.

## S2 · A moves table for connecting texts

`tracks/_moves.py`. `MOVES: dict[Action, TextMove]` with `starts`, `leaves` and `logs: bool`:

- **edit** writes the text and leaves `ready`. **approve** and **self-approve** start from `ready` or `approved`
  and leave `approved`. **rewrite** leaves `rewriting`; **rewritten** starts from `rewriting` and leaves `ready`.
  All of these log a review event, as today.
- **generated** (the model's texts for a bundle) and **unrewritten** (a rewrite that failed: `ready` with text,
  else `pending`) are moves that log nothing, which the table now says. Today `_restored` does both unnamed. The
  review history stays as it reads now.
- **One writer.** `moved(item, action, change, *, by=None, note="")` writes text, origin, flags and the state
  together. `_reviewed` and `_restored` go.

## S3 · Choices and their types

- **`TextChoices`, stored:** `ContentRequest.State`, `RequestDecision.Action`, `ContentRequest.Type` (its
  `request_type`), `ConnectingText.State`, `ConnectingText.Origin`, `TextReviewEvent.Action` and
  `Proposal.Outcome` (accepted, discarded, or none).
  - Adding `choices` changes no column; the migrations it makes are the only ones.
- **`Literal`, derived:** a request's stage, its grouping word, and a job's word as bundles, skeletons and
  proposals show it.
  - `GROUPING_WORDS` stays its own table, keyed by `Job.State`, beside `jobs.WORDS`. It means something else
    (*can this be grouped yet?*), so it is not folded in.
- **The API's fields and parameters** take those types, and the queue's `state` becomes `ContentRequest.State | None`.
  An unknown state is then refused with 422 instead of matching nothing. `openapi.json` and `schema.ts` are
  regenerated, and the web's copies (`STATES`, `STAGES`, the `includes` lists) take the unions and lists from
  `api/vocabulary.ts`.

## S4 · One label per state

- **Labels live on the choices** (`OPEN = "open", "Open"`). The derived `Literal`s get a `LABELS` dict beside
  them.
- **`x-vocabulary` gains `labels`**, keyed by the type's name in TypeScript, and `npm run api-types` writes
  `LABELS` into `api/vocabulary.ts`.
- **The web's label tables read `LABELS`:** the workbench header's `STATE`, `DraftsTable`'s words, the requests
  and implementing pages, and the tracks page's text states. Each keeps its own styling (a tag's colours are the
  page's, not the word's).
- **The one disagreement, settled:** a draft that is open reads **"Open"** everywhere. The workbench header said
  "Draft", which on a draft's own page says nothing. This is the only word that changes; every other label is
  today's.

## S5 · The guards

- **One home.** `test_one_home.py` takes `LISTS` from the choices themselves: every `TextChoices` under
  `code_api`, beside code-schema's lists. The hand-written `Role` and `DraftState` sets go, so a new state is
  guarded without being listed twice.
- **Writers.** `tests/guards/apps.py` also finds a state or outcome key in a dict literal, and a `**` into a
  model's `save`, `update` or `create`, outside the field's writer. Each check is watched failing against the
  `changes = {"state": …}` it replaces. WRITERS names the new writers (`requests._moves.decided`,
  `tracks._moves.moved`).

## What does not change

- Drafts' moves.
- The order and sentences of every refusal, apart from S3's 422.
- Every route's path.
- The review history's rows.
- Every word on a page but "Draft" → "Open".

## Rejected

- **One generic state machine for drafts, requests and texts.** The three log different rows (an event with
  counts, a decision with targets, a review event with a body) and lock differently, so a shared class would be a
  table plus three adapters. A table per model, shaped alike, is the pattern drafts already set.
- **Logging the model's generation as review events.** It would add rows to every bundle's review history that
  no reviewer did. Instead the table names the two moves that log nothing.
- **Labels in the web only.** A label is a word Studio shows; the one-home rule is that a list has one home, and
  the choice already is that home. Putting labels in TypeScript would make a second list to keep in step.
- **Folding `GROUPING_WORDS` into `jobs.WORDS`.** Both are keyed by job state but say different things (*pending*
  is not *queued* to someone grouping).
