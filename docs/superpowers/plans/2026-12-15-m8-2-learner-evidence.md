# M8.2 Learner evidence — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Record every answer in an append-only log in the browser, derive *known* from it, show it
on the route and node pages, and sync it to a signed-in learner's account.

**Architecture:** A pure TypeScript module `apps/web/src/learner/` owns the entry format and the
rules (`log.ts`, `known.ts`); `store.ts` keeps entries in IndexedDB (memory fallback); `sync.ts`
is one reconciler run whenever who is signed in changes or entries are appended. A new Django app,
`code_api.learning`, stores and validates entries and derives nothing.

**Tech Stack:** Django + Ninja, Postgres, Redis; React 19, TanStack Query 5, vitest, `fake-indexeddb`
(dev only).

**Spec:** `docs/superpowers/specs/2026-12-15-m8-2-learner-evidence-design.md` (D1–D7). Read it
first; this plan names files, signatures and tests, not the reasons.

## Global Constraints

- Entry format exactly as spec D1, `v: 1`; kinds `answer`, `shown`, `known` (`source: "checks" |
  "own-word"`), `forgotten`. `check` is a try id or the literal `problem`.
- Batches ≤ 100 entries; `GET` pages ≤ 1,000; 60 batches a minute per account; ids and checks ≤ 200
  characters; `hints` 0–20; `at` ≤ 1 day ahead of the server clock.
- No runtime npm dependency is added. `fake-indexeddb` is a dev dependency, pinned exactly.
- The server derives nothing from evidence; nothing under `code_api/studio` imports
  `code_api.learning` (invariant 9).
- No count, streak or score shown to learners (invariant 10); *Known* spends no colour (ink).
- Copy, exactly: `Known`, `I've forgotten this`, `I've got this`.
- New diagnostics: `CS0340` (warning, `refuses: false`), `CA0115` (invalid or oversized batch,
  422), `CA0116` (too many batches, 429). Regenerate `docs/reference/diagnostics.md`.
- After API changes: export `openapi.json`, then `npm run api-types`.
- Run pytest with CI's `env:` (memory: CI env before push). Commit per task; `Co-Authored-By:` line.

## Review Focus

1. **IndexedDB unavailable** (private window, `indexedDB.open` throws or errors): pages still mark
   and show *known* for the tab. Test in Task 6.
2. **Two tabs open**: an answer in one shows as known in the other without a reload. Test in Task 7
   (BroadcastChannel message invalidates the other client's cache).
3. **A resend after a timeout** (server stored the batch, browser never saw the 200): nothing is
   duplicated and the browser marks them sent next time. Test in Task 3 and Task 7.
4. **Sign-out while offline**: the unsent entries survive, hidden, and go up at that account's
   next sign-in; a different account never sees them. Test in Task 7.
5. **A node whose checks change after it was known** (a try added): it stays known; and a node
   forgotten then answered wrong once stays not known. Test in Task 5.

---

### Task 1: The boards

**Files:**
- Modify: `.design/build_pages.mjs` (the L5 Node board near line 459, and the First steps board)
- Generated: `.design/Node.dc.html`, `.design/NodeFirstSteps.dc.html`

- [ ] **Step 1:** Add the end-of-page element to the Node board, after the problem: a row with a
  check mark and `Known` in ink, and `I've forgotten this` as a quiet text link beside it. Add a
  second state for a node with no checks: a bordered button `I've got this`. Same on
  NodeFirstSteps, above its *Next* card, at First steps' larger size. No new token; ink only.
- [ ] **Step 2:** `node .design/build_pages.mjs`; open both boards in Chrome, light at 1440 and dark.
- [ ] **Step 3:** Publish to the canvas and show the operator; adjust until approved.
- [ ] **Step 4:** Commit: `design: the node page's Known and I've got this`.

### Task 2: CS0340, a node with no try questions

**Files:**
- Modify: `packages/code-schema/src/code_schema/diagnostics.yml` (after `CS0339`),
  `packages/code-schema/src/code_schema/node.py` (where `TRY_FIELD` is read, ~line 181)
- Test: `tests/schema/test_questions.py` (or the file that tests CS0338/CS0339)
- Regenerate: `docs/reference/diagnostics.md`

- [ ] **Step 1: Failing tests.** `test_a_node_without_try_questions_warns_cs0340`: a node built in
  `tmp_path` with no `try:` field validates with exactly one problem, code `CS0340`, severity a
  warning (`refuses` false), on `node.yaml`. `test_a_node_with_a_try_question_does_not_warn_cs0340`.
  `test_cs0340_never_refuses_a_save`: the studio save of such a draft succeeds (in
  `apps/api/tests/`, the save test module).
- [ ] **Step 2:** Run; expect FAIL (unknown code / no problem).
- [ ] **Step 3:** Declare `CS0340` (`emitted_by: schema`, `concern: questions`, `says: a node has no
  try questions`, `refuses: false`, fix and explanation from spec D6). Emit it in `node.py` when
  `node.questions` is empty, line 1 of `node.yaml`.
- [ ] **Step 4:** `uv run pytest tests/schema apps/api/tests -q`; update any test that pinned a
  fixture node's problem list (the 24 fixture nodes with no tries now warn). Then
  `uv run code-schema diagnostics --write docs/reference/diagnostics.md`.
- [ ] **Step 5:** Commit: `feat(schema): CS0340 warns a node has no try questions (#525)`.

### Task 3: The server stores evidence

**Files:**
- Create: `apps/api/src/code_api/learning/{__init__,apps,models,evidence,evidence_api}.py`,
  `apps/api/src/code_api/learning/migrations/0001_initial.py`
- Modify: `config/settings.py` (`INSTALLED_APPS += "code_api.learning"`), `code_api/api.py`
  (mount the router on the account's router, under `/api/account/evidence`),
  `diagnostics.yml` (`CA0115`, `CA0116`)
- Test: `apps/api/tests/test_evidence_api.py`

**Interfaces:**
- Produces: `Evidence` model (spec D4 fields; `seq` a `BigAutoField`-backed sequence or a
  dedicated Postgres sequence, monotonic across the table); `evidence.store(user, entries:
  list[EntryIn]) -> int` (highest seq held); `evidence.after(user, seq: int, limit: int = 1000)
  -> tuple[list[Evidence], bool]`; `evidence.highest(user) -> int | None`;
  `evidence.as_entry(row) -> dict` (the entry as the browser wrote it).
- Schemas: `EntryIn` is a discriminated union on `kind` (`AnswerIn`, `ShownIn`, `KnownIn`,
  `ForgottenIn`), each with `id: UUID`, `v: Literal[1]`, `at: datetime`, `node: str`.

- [ ] **Step 1: Failing tests** (all `django_db`, signed-in client from `test_account_api.py`'s
  helpers):
  - `test_a_batch_is_stored_and_answers_the_highest_seq`
  - `test_a_resent_batch_adds_nothing` (post twice; count unchanged; same `seq` answered)
  - `test_a_batch_over_100_is_refused_ca0115_and_nothing_is_stored`
  - `test_an_invalid_entry_is_refused_ca0115_naming_its_index` (e.g. `hints: 21` at index 3;
    body `code == "CA0115"`, message names `3`; nothing stored)
  - `test_an_entry_more_than_a_day_ahead_is_refused`
  - `test_a_node_missing_from_the_index_is_kept`
  - `test_get_after_pages_by_1000_with_next` (1,001 rows → 1,000 and `next`, then 1)
  - `test_one_account_never_reads_anothers_evidence`
  - `test_signed_out_is_401` (POST and GET), `test_post_needs_csrf`
  - `test_61st_batch_in_a_minute_is_429_ca0116` (Redis; mark like the other Redis tests)
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Build the app, model, migration (`makemigrations learning`), `evidence.py`
  (store in one transaction with `bulk_create(ignore_conflicts=True)` on `(user, client_id)`),
  `evidence_api.py` (`POST ""` → `{"seq": int | None}`, `GET ""?after=` → `{"entries": [...],
  "next": int | None}`), and the limiter: `INCR evidence:{public_id}:{minute}` with
  `EXPIRE 60` through `code_api.redis.client()`.
- [ ] **Step 4:** `uv run pytest apps/api/tests/test_evidence_api.py -q` passes; `manage.py
  makemigrations --check --dry-run` clean.
- [ ] **Step 5:** Commit: `feat: the account stores its evidence log (#525)`.

### Task 4: Evidence in export, anonymise, `/api/me` and invariant 9

**Files:**
- Modify: `apps/api/src/code_api/accounts/account.py` (`export`, `anonymise`),
  `apps/api/src/code_api/accounts/api.py` (`MeOut.evidence_seq: int | None`)
- Test: `apps/api/tests/test_account_api.py`, `apps/api/tests/test_evidence_api.py`,
  `tests/repo/test_app_dependencies.py` (or a new `test_evidence_private.py` beside it)
- Regenerate: `apps/api/openapi.json`, `apps/web/src/api/schema.ts`

- [ ] **Step 1: Failing tests:** `test_export_holds_the_evidence_in_seq_order` (entries equal what
  was posted, `format` still 1); `test_anonymise_deletes_the_evidence`;
  `test_pruning_an_unverified_account_deletes_its_evidence`; `test_me_says_the_highest_seq`
  (`null` signed out, `null` with none, the max after a post);
  `test_nothing_in_studio_imports_learning` (scan `apps/api/src/code_api/studio/**/*.py` for
  `code_api.learning`). Watch the last one fail against a planted import, then remove it.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement; the account module imports `code_api.learning.evidence` (accounts may,
  studio may not).
- [ ] **Step 4:** Pass; export the schema (CLAUDE.md command), `npm run api-types` in `apps/web`.
- [ ] **Step 5:** Commit: `feat: export, anonymise and /api/me carry the evidence (#525)`.

### Task 5: The pure log and the rule for *known*

**Files:**
- Create: `apps/web/src/learner/log.ts`, `apps/web/src/learner/known.ts`
- Test: `apps/web/src/learner/known.test.ts`

**Interfaces:**
- Produces (`log.ts`): `type Entry` (spec D1, verbatim); `type Event = { kind: "answer"; check:
  string; right: boolean; hints: number } | { kind: "shown"; check: string } | { kind: "known";
  source: "checks" | "own-word" } | { kind: "forgotten" }`; `entryOf(node: string, event: Event,
  now?: Date, id?: string): Entry` (fills `id`, `v: 1`, `at`, and `misconception: null`,
  `stepBack: null` on answers).
- Produces (`known.ts`): `known(entries: readonly Entry[]): Set<string>`; `passed(checks: readonly
  string[], node: string, entries: readonly Entry[]): boolean` (false for an empty `checks`);
  `checksOf(node: NodeOut): string[]` (try ids, plus `"problem"` when `node.problem`).

- [ ] **Step 1: Failing tests** (`known.test.ts`):
  - `known` is the latest of `known`/`forgotten` per node by `at` then `id`; answers alone never
    make a node known.
  - `passed` is true once every check has a right answer; a hint-used right answer counts; a
    check with only `shown` does not; a right answer after `shown` does.
  - **Only answers after the node's latest `forgotten` count:** right answers, then `forgotten`,
    then one wrong answer → `passed` false.
  - Checks added later do not unmark: a `known` entry stands when `checksOf` grows (`known` alone
    decides).
  - An entry with an unknown `v` or `kind` is ignored, never thrown on.
- [ ] **Step 2:** `npm test -- learner`; expect FAIL.
- [ ] **Step 3:** Implement; no React, no storage, no fetch in these two files.
- [ ] **Step 4:** Pass; `npm run typecheck`, `npm run lint`.
- [ ] **Step 5:** Commit: `feat(web): the evidence log and the rule for known (#525)`.

### Task 6: The browser store

**Files:**
- Create: `apps/web/src/learner/store.ts`
- Test: `apps/web/src/learner/store.test.ts`
- Modify: `apps/web/package.json` (`npm install -D -E fake-indexeddb@6.2.9`)

**Interfaces:**
- Produces: `type Stored = Entry & { owner: string | null; sent: boolean }`; `interface Store {
  add(entries: Stored[]): Promise<void>` (skips ids already held); `owned(owner: string | null):
  Promise<Stored[]>`; `markSent(ids: string[]): Promise<void>`; `adopt(owner: string):
  Promise<void>` (null → owner); `dropSent(except: string | null): Promise<void>` (deletes sent
  entries of every other owner); `forget(owner: string): Promise<void>` (all of its entries);
  `seen(owner: string): Promise<number>`; `setSeen(owner: string, seq: number): Promise<void>` }`;
  `openStore(): Promise<Store>` (IndexedDB `code-learner` v1, stores `entries` with indexes
  `node`, `owner`, and `meta`; on any open failure, `memoryStore()`); `memoryStore(): Store`.
- IndexedDB keys: `owner` is stored as `""` for signed-out entries (IndexedDB cannot index
  `null`); the interface speaks `null`.

- [ ] **Step 1: Failing tests**, run against both `openStore()` (with `fake-indexeddb/auto`) and
  `memoryStore()` through one `describe.each`: add/owned/skip-duplicate, `adopt`, `markSent`,
  `dropSent` keeps unsent entries of other owners and every entry of `except`, `forget`,
  `seen`/`setSeen` per owner. Plus `test: openStore falls back to memory when indexedDB.open
  throws` (stub `indexedDB.open` to throw).
- [ ] **Step 2:** Run; FAIL.
- [ ] **Step 3:** Implement (~60–100 lines, promise wrappers over requests and transactions).
- [ ] **Step 4:** Pass; typecheck, lint.
- [ ] **Step 5:** Commit: `feat(web): the evidence store, IndexedDB or memory (#525)`.

### Task 7: Sync and the `useEvidence` hook

**Files:**
- Create: `apps/web/src/learner/sync.ts`, `apps/web/src/learner/useEvidence.ts`,
  `apps/web/src/api/evidence.ts`
- Modify: `apps/web/src/api/queries.ts` (`queryKeys.evidence: (owner: string | null) =>
  ["evidence", owner]`), `apps/web/src/App.tsx` (mount `<EvidenceSync />` once),
  `apps/web/src/api/auth.ts` (`signOut` sends first), `apps/web/src/account/AccountPage.tsx`
  (after delete, `forget(owner)`)
- Test: `apps/web/src/learner/sync.test.ts`, `apps/web/src/learner/useEvidence.test.tsx`

**Interfaces:**
- Consumes: Task 3's endpoints, Task 4's `MeOut.evidence_seq`, Task 5's `Entry`, `entryOf`,
  Task 6's `Store`.
- Produces (`api/evidence.ts`): `sendEvidence(entries: Entry[], keepalive?: boolean): Promise<{
  seq: number | null }>`; `fetchEvidence(after: number): Promise<{ entries: Entry[]; next: number
  | null }>`.
- Produces (`sync.ts`): `reconcile(store: Store, owner: string | null, serverSeq: number | null,
  api): Promise<void>` — the one reconciler: when `owner` is set, `adopt(owner)`, send its unsent
  entries in batches of 100 oldest first (`markSent` each acknowledged batch), and when
  `serverSeq > seen(owner)` fetch `after=seen` until no `next`, `add` them as sent and `setSeen`;
  always `dropSent(owner)`. `flush(store, owner, keepalive): Promise<boolean>` — send only.
- Produces (`useEvidence.ts`): `useEvidence(): { entries: Entry[]; known: Set<string>; append(node:
  string, event: Event): void }` — reads `owned(current)` through TanStack Query under
  `queryKeys.evidence(owner)`; `append` writes the store, `setQueryData` in place, posts on
  `BroadcastChannel("code-learner")`, and schedules `flush` 2 s after the last append when signed
  in. `EvidenceSync` runs `reconcile` when `useMe`'s `public_id` or `evidence_seq` changes, and
  `flush(..., keepalive: true)` on `visibilitychange` to hidden; a broadcast invalidates
  `queryKeys.evidence`.

- [ ] **Step 1: Failing tests** (`sync.test.ts`, memory store, a fake `api`):
  - signed-out entries are adopted and sent at sign-in;
  - same owner: only unsent entries are sent; a batch of 250 goes as 100, 100, 50;
  - a resend whose first answer was lost marks them sent and duplicates nothing (the fake api
    dedupes by id, like the server);
  - another owner's unsent entries stay, are never in `owned(current)`, and go up when that owner
    signs in again; its sent entries are dropped;
  - `serverSeq` ahead of `seen` fetches in pages; level fetches nothing; a new browser starts at 0;
  - a failed send changes nothing and the next `reconcile` retries.
  - `useEvidence.test.tsx`: `append` shows in `known` without a refetch; a second
    `QueryClient` on the same channel sees it after the broadcast; `signOut` posts the unsent
    entries before `DELETE /auth/session` (assert fetch call order through `test-kit`'s fake);
    sign-out while the send fails keeps the entries (owner hidden), and the page shows none.
- [ ] **Step 2:** Run; FAIL.
- [ ] **Step 3:** Implement. `signOut` in `api/auth.ts` takes an optional `before?: () =>
  Promise<unknown>`; `AccountMenu` and `JoinPage` pass `flush` through a `useLeave()` from
  `useEvidence.ts`, so `api/` stays free of `learner/`.
- [ ] **Step 4:** Pass; typecheck, lint, `npm test`.
- [ ] **Step 5:** Commit: `feat(web): sync the evidence log with the account (#525)`.

### Task 8: The pages read and write evidence

**Files:**
- Modify: `apps/web/src/node/TryQuestion.tsx`, `Problem.tsx`, `Body.tsx`, `NodePage.tsx`,
  `FirstSteps.tsx`, `apps/web/src/route/RoutePage.tsx`, `apps/web/src/url.ts`
- Create: `apps/web/src/node/Known.tsx`
- Test: `TryQuestion.test.tsx`, `Problem.test.tsx`, `NodePage.test.tsx`, `FirstSteps.test.tsx`,
  `RoutePage.test.tsx`, `apps/web/src/node/Known.test.tsx`

**Interfaces:**
- Consumes: Task 5's `Event`, `passed`, `checksOf`; Task 7's `useEvidence`.
- Produces: `onEvent?: (event: Event) => void` on `TryQuestion`, `Problem` and `Body` (Body passes
  it through); `useKnown(): { known: string[]; urlKnown: string[] }` in `url.ts`
  (`known` = union of evidence and URL, sorted; `urlKnown` for links); `<Known node={NodeOut} />`.

- [ ] **Step 1: Failing tests:**
  - TryQuestion: a right answer emits `{kind:"answer", check:id, right:true, hints:n}`; each
    wrong answer emits one with `right:false`; *show answer* and the second wrong try each emit
    `{kind:"shown"}` once.
  - Problem: the server's verdict emits `{kind:"answer", check:"problem", right, hints}`.
  - Known: no checks → `I've got this`, clicking appends `known/own-word` and shows `Known`;
    checks not passed → renders nothing; answering the last check right shows `Known` (page
    appends `known/checks` once); `I've forgotten this` appends `forgotten` and the node page
    shows its checks' state again (nothing, or the button).
  - NodePage/FirstSteps: `Known` sits at the end of the article (FirstSteps: above *Next*); a known
    need keeps its check mark from evidence.
  - RoutePage: a node known in evidence drops from the route like `?known=`; links written by the
    page carry only the URL's `known`.
  - Done-when, in a page test: answer de Bruijn's six tries and its problem → reload (new
    `QueryClient`, same store) → the route drops *de Bruijn graphs*.
- [ ] **Step 2:** Run; FAIL.
- [ ] **Step 3:** Implement; *Known* in ink, matching Task 1's board.
- [ ] **Step 4:** Pass; `npm test`, typecheck, lint, build.
- [ ] **Step 5:** Commit: `feat(web): answers are evidence; the pages show known (#525)`.

### Task 9: Acceptance

- [ ] **Step 1:** Full checks with CI's env: `uv run pytest`, `ruff check`, `ruff format --check`,
  `mypy`, Django checks, `npm test`, `npm run typecheck`, `npm run lint`, `npm run build`.
- [ ] **Step 2:** Browser walk (native API on the fixtures, `npm run dev`): answer de Bruijn's
  checks signed out → known on the route → reload → still known → sign up/in → in a second
  browser profile sign in → known there. Mark a no-check node *I've got this*, forget it. Compare
  the node page's end with the boards, light at 1440 and dark. Studio Checks shows CS0340 on a
  fixture draft and still submits.
- [ ] **Step 3:** A fresh reviewer over the branch; fix findings test-first, issues first.
- [ ] **Step 4:** Journal entry `docs/notes/journal/2026-12-15-m8-2-build.md`; commit
  `docs(journal): M8.2 learner evidence`. Push and open the PR (spec, plan, build) when the
  operator says.
