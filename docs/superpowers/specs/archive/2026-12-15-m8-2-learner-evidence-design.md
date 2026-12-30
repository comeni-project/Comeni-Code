# M8.2 — Learner evidence

> **Replaced in part** by [answers are kept](../2026-12-30-self-host-2-answers-are-kept-design.md) (2026-12-30): the server
> checking each kind (D4), and deleting sent answers or comparing by `evidence_seq` (D5).

Part of M8 (#523, this part #525). The parts list and the decision that evidence is written in the
browser and synced to the account are in the journal entry of 2026-12-03 on M8's parts.

## Why

The weaver needs one fact per node: is it known? Today that fact lives only in the URL's `known`,
which a learner must carry by hand, and no answer is recorded anywhere. The tutor spec (T7) asks
that **every answer is stored as evidence from the first day**, so that review (M8.5), self-tests
(M8.7), Home (M8.8) and Explore (M8.9) can all be derived from it later without a migration. This
part builds the log, derives *known* from it, and makes it follow a signed-in learner between
browsers.

The operator asked for the most intuitive behaviour for learners, and for the shape that is
maintainable long term (2026-12-15).

## Goals

- **Every answer to a try question or a problem is appended to a log in the browser**, signed in
  or not.
- **A node becomes known in a way a learner expects:** by passing its checks when it has them, by
  saying so when it has none, and it stops being known only when the learner says they forgot it.
- **The route and node pages show what the log says is known**, across a reload.
- **A signed-in learner's log follows them** to a second browser, and an export carries it; deleting
  the account deletes it.
- **Studio warns an author** when a node has no try questions.

*Done when:* answering a node's checks makes it known on its route, across a reload, and on a
second browser after signing in.

**Non-goals:** placement (M8.3), step backs (M8.4, which only fills a field defined here), review
scheduling (M8.5), self-tests and exam answers (M8.7), Home and Your knowledge (M8.8), any
aggregate for authors, mastery levels or decay.

**Anti-goals:** a count, streak or score shown for evidence (invariant 10); any Studio page or
endpoint that shows one learner's evidence (invariant 9); a round trip per answer; a page that
breaks or nags when storage is unavailable; *known* computed twice, in two languages.

## Approaches

1. **An append-only log in the browser, synced in batches to the account (chosen, M8 parts entry).**
   Pages stay fast and work signed out; the server keeps a copy that a second browser fetches.
2. *The server keeps only the set of known nodes.* Smaller, but T7 requires every answer, and
   review and self-tests need them. Rejected.
3. *Each answer is a request to the server.* A round trip per answer, and nothing signed out.
   Rejected (and against the client-side-first rule).

How a node with no checks becomes known (operator, 2026-12-15):

1. **An *I've got this* button on such nodes only, recorded as the learner's own word (chosen).**
   It is what learners expect from "mark as done" elsewhere, and the log keeps it apart from
   evidence from answers.
2. *Only placement (M8.3).* Placement needs questions too, and most nodes would stay unknowable.
   Rejected.
3. *The node's exam pool.* Blurs checks into self-tests (M8.7). Rejected.
4. *Reading the page.* Nothing was decided by the learner; *known* would stop meaning anything.
   Rejected.
5. *The button on every node.* It would let a learner skip the checks the node has. Rejected.

## Decisions

### D1. The log

A pure TypeScript module, `apps/web/src/learner/`, owns the format; no React, no storage, no
fetch in `log.ts` and `known.ts`.

An **entry** is:

```ts
type Entry = {
  id: string;        // crypto.randomUUID(), made once in the browser; the idempotency key
  v: 1;              // the entry format; readers accept every v ever written
  at: string;        // ISO 8601, the browser's clock
  node: string;      // a node id
} & (
  | { kind: "answer"; check: string; right: boolean; hints: number;
      misconception: string | null; stepBack: string | null }
  | { kind: "known"; source: "checks" | "own-word" }
  | { kind: "shown"; check: string }
  | { kind: "forgotten" }
);
```

- `check` is a try question's id, or `problem` for the node's problem.
- `hints` is how many hints were open when the answer was given.
- `misconception` is the title of the misconception callout a wrong answer matched, else `null`.
  Try questions match none today; the field is there so step backs and exam answers fill it
  without a new version.
- `stepBack` is the node a learner was sent back to; always `null` until M8.4.
- `shown` records that a check's answer was revealed: by *show answer*, or after `TRIES` (2)
  wrong answers, as `TryQuestion` does today. Each wrong answer before it is its own `answer`
  entry. Logged so review and self-tests can tell a reveal from a pass (builder check; my call).
- **A new field or kind is a new `v`.** Old entries are never rewritten or migrated; `known.ts`
  and its successors read every version.

### D2. What makes a node known

- **`known(entries)`** returns the set of nodes whose latest `known` or `forgotten` entry (by
  `at`, then `id`) is `known`. It is the only rule; the route page needs nothing but the log.
- **A node with checks** (try questions, a problem, or both): when an answer leaves every check
  answered right at least once, the node page appends `known` with `source: "checks"`.
  - Hints are allowed. A check whose answer was shown (D1) is not answered right; answering it
    right later, after a reload, is.
  - **Only answers after the node's latest `forgotten` count** (builder check; my call):
    forgetting means the checks must be passed again.
  - `passed(node, entries)` is the pure test, run by the node page after each answer, over that
    node's checks as the API serves them now.
  - Checks added to a node later do not unmark it: the `known` entry stands.
- **A node with no checks** shows **I've got this** at the end of the page; it appends `known`
  with `source: "own-word"`.
- **A known node** shows *Known*, with a check mark, at the end of the page, and an **I've
  forgotten this** link, which appends `forgotten`. Forgetting a node does not erase its answers;
  passing its checks again (or the button) marks it known again.
- **The URL's `known` still counts.** A page's *known* is the union of the log's and the URL's, so
  shared links keep working; links the app writes carry only what the URL already carried.
- **Which nodes count `own-word` versus `checks` is kept for later parts** (self-tests start with
  `own-word` nodes, as T7.1 starts with shaky ones). This part shows both the same way.

### D3. Browser storage

- **One IndexedDB database, `code-learner`, version 1**, with two stores: `entries` (keyed by
  `id`, indexes on `node` and `owner`) and `meta` (`seen`: the last server sequence fetched, per
  owner). **Each stored entry carries `owner`** (an account's `public_id`, or `null` for
  signed-out answers) and `sent` (acknowledged by the server). Both are the store's, never part
  of the entry sent or exported.
- **A small module written here** (`learner/store.ts`, about 60 lines) wraps it; no runtime
  library is added. Tests use `fake-indexeddb` (a dev dependency).
- **When IndexedDB cannot be opened** (a private window, a blocked upgrade), the store falls
  back to memory for the tab, silently. Pages still work; nothing is kept past the tab.
- **One React hook, `useEvidence()`**, reads the log once per tab and keeps it in TanStack Query's
  cache under `queryKeys.evidence`; `append(entry)` writes the store, updates the cache in place
  (no refetch) and schedules a send. Another tab picks the change up through a
  `BroadcastChannel("code-learner")` message, which invalidates its cache.

### D4. The server

- **`code_api.learning`**, a new app, holds `Evidence`:
  `user` (FK, `on_delete=CASCADE`), `client_id` (UUID), `seq` (bigint, from a sequence, ordered),
  `at` (timestamptz, the browser's), `node` (text, never a foreign key, as elsewhere), `kind`
  (text), `payload` (jsonb: the rest of the entry, `v` included), `received_at`. Unique
  `(user, client_id)`; index `(user, seq)`.
- **The server stores and validates; it derives nothing.** No Python copy of `known`. A server
  reader, if one is ever needed (author aggregates), is a new decision.
- **Validation** is per `v` and `kind`: a Ninja schema per version, a node id and check id of at
  most 200 characters, `hints` 0–20, `at` no more than a day ahead of the server's clock. The
  node need not exist in the live index: content changes, and evidence outlives it.
- `POST /api/account/evidence` (signed in, CSRF): at most 100 entries. Entries already held
  (by `client_id`) are skipped, so a resend adds nothing. Answers `{ "seq": <highest seq now
  held> }`. Over 100, or an invalid entry, is 422 with a new `CA` code naming the entry's index;
  nothing in the batch is stored. A per-account limit of 60 batches a minute, a Redis
  counter (the repo has no rate limiter yet; builder check, my call).
- `GET /api/account/evidence?after=<seq>` (signed in): up to 1,000 entries with `seq > after`,
  in order, and `next` when more remain.
- **`account.export`** gains `"evidence"`: every entry, as the browser wrote it, in `seq` order.
  `format` stays 1 (a new key, nothing removed).
- **`account.anonymise`** deletes the account's evidence in its transaction. The unverified-
  account prune (M8.1) deletes it by the cascade.
- **Invariant 9:** no Studio route reads `Evidence`. A repository test asserts that nothing under
  `code_api/studio` imports `code_api.learning`.

### D5. Sync

- **What is sent:** the signed-in account's entries not yet `sent`, in batches of 100, oldest
  first. An acknowledged batch is marked `sent`. A failed send changes nothing and tries again at
  the next trigger.
- **When:** two seconds after the last append; when the page is hidden (`visibilitychange`,
  `fetch` with `keepalive`); at sign-in. Never on a timer, and never while signed out.
- **Knowing when to fetch, without a request of its own** (builder check; my call): `/api/me`,
  which every page already asks through `useMe`, gains `evidence_seq`, the account's highest
  `seq` (`null` signed out or with none). When it is ahead of `meta.seen`, the browser asks
  `GET …?after=seen` until no `next`; fetched entries are stored, owned and `sent`, if their `id`
  is new. A new browser starts from 0, in pages.
- **A page reads only the entries owned by whoever is signed in now** (builder check; my call):
  the account's, or the `null` ones when signed out. Another account's entries are never shown,
  whatever happened to its session.
  - **Signing in adopts** the `null` entries: their owner becomes the account, and they are sent.
  - **Another account's unsent entries** (a session that ended on the server, a sign-out whose
    send failed) stay in the store, hidden, and are sent when that account next signs in on this
    browser. Its sent entries are deleted at any sign-in, since the server has them.
- **Signing out** sends the account's unsent entries, then deletes its entries from the store;
  any that could not be sent stay, hidden (above). The page then reads the signed-out log, empty.
- **Deleting the account** deletes its entries from the store.

### D6. Studio: a node with no try questions

- **A new warning, CS0340** (`concern: questions`, `refuses: false`): *a node has no try
  questions*. Fix: *add a try question; until then learners can mark the node known only on
  their own word.* It is emitted by `code-schema` on any node with no try questions, shows in
  verify and Checks like every warning, and never blocks a save, a submit or a landing.
- A node with a problem but no try question still warns: the problem is the harder, later check.
- `code-schema diagnostics --write` regenerates the reference.

### D7. The pages

- **Node page (L5, and First steps):** the end of the page shows one of
  *Known ✓ · I've forgotten this*, or *I've got this* (no checks), or nothing (checks not yet
  passed). TryQuestion and Problem call `onAnswer` with right, hints and the check's id; the
  page appends the entry and runs `passed`. No other change to how questions look.
- **Route page (L4) and the stop panel:** the route is asked with the union of known (D2), so
  known stops drop as they do with the URL's `known` today. Known needs on the node page keep
  their check mark from the same union.
- **A board comes first:** the end-of-page element is added to the Node and NodeFirstSteps
  boards (light and dark) in `.design/build_pages.mjs` and shown on the canvas before the pages
  are built. On First steps it sits above its *Next* ending. It spends no
  colour: *Known* is ink, as *settled* is (invariant 11).

## What is left to the plan

- Module and file names inside `learner/` beyond those named here.
- Where `onAnswer` is threaded through `Body` and `FirstSteps`.
- The exact `CA` codes (next free in the account band) and their words.
- The test list: each D-section gets tests first; the sync rules in D5 each get a case
  (adopt, same owner, another owner's hidden unsent entries, failed sign-out send, resend
  idempotent, paging, `evidence_seq` ahead and level).

## Open, outside this part

- Self-reported *known* is shown like any other until M8.7 decides how self-tests treat it.
- A check renamed in content orphans its old answers (the node's `known` entry stands). Node ids
  do not change after landing, so v1 accepts it.
- Clock skew: `at` is the browser's. Ordering ties break on `id`; review (M8.5) may prefer `seq`.
