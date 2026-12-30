# Answers are kept: implementation plan

> **For agentic workers:** use superpowers:executing-plans, task by task. Test first; watch each test fail.

**Goal:** a browser and the server notice when they hold different answers, and mend it.

**Architecture:** both work out one fingerprint of an account's answer ids. `reconcile` compares it, exchanges what is new, and reads the whole log only when
that was not enough. The server keeps entries as text and understands only their `id`; `log.ts` alone knows the kinds.

**Spec:** [answers are kept](../../specs/archive/2026-12-30-self-host-2-answers-are-kept-design.md) (A1–A6). Issue #626. **Execution:** native.

## Global constraints

- A fingerprint is 32 lower-case hex digits; an empty log's is 32 zeros. A batch holds 100 entries, a page 1,000, an entry 16 KB.
- The IndexedDB database stays `code-learner`, version 1. No library is added.
- Nothing is deleted from a browser but by *Sign out* with equal fingerprints, or by deleting the account.

## Review focus

1. An answer given while a sign-out is under way: kept, unsent. (Task 3)
2. Two tabs mending at once: nothing lost, nothing doubled. (Task 3)
3. An id written in upper case, or without hyphens: refused or the same number on both sides. (Tasks 1, 2)
4. An entry with a NUL, half a surrogate pair, or `NaN`: kept or refused, never a 500 and never a page nobody can read. (Task 1)
5. An account whose log is longer than a page, after a restore: read whole, over several pages. (Task 3)

### Task 1: The server keeps what it is given (A1, A4)

**Files:** `learning/{models,evidence,api,services}.py`, a migration, `accounts/api.py`, `diagnostics.yml`; `tests/fixtures/evidence-fingerprints.json`; `test_evidence_api.py`, `test_shared_cases.py`.

**Produces:** `evidence.fingerprint(user) -> str`; `MeOut.evidence: str | None`; `StoredOut {evidence}`; `PageOut {entries, seen, more, evidence}`.

- [ ] Tests, then: the row is `user, client_id, payload (text), received_at`; `read` takes an object with a hyphenated UUID `id`, at most 16 KB as JSON, no `NaN`.
- [ ] The migration, tried on rows written by the old model.

### Task 2: The browser's half of the comparison (A1, A5, A6)

**Files:** `learner/fingerprint.ts`, `learner/log.ts` (`readable(entry: unknown): entry is Entry`), `learner/store.ts`; their tests.

**Produces:** `fingerprint(ids: Iterable<string>): string`; `Store.hold(owner, held: ReadonlySet<string>)`, which marks each entry sent or not by whether the server holds it;
`Store.forget(owner, only?: "sent")`. `dropSent` goes.

### Task 3: One path to agreement (A2, A3)

**Files:** `learner/{sync,evidence,useEvidence}.ts` and tests; `api/schema.ts` by `npm run api-types`.

**Produces:** `reconcile(store, owner, server: string | null, api): Promise<boolean>`, whether the two are seen to agree. `signOutAfterSending` forgets only on true.

- [ ] `reconcile` against a server that lost the newest, the middle, or all; that gained some; that fails; that never agrees.

### Task 4: On the real stack

- [ ] In Chrome: answer, back up Postgres, answer more, restore, sign in, count. Then every suite, a fresh reviewer, the journal, the pull request.
