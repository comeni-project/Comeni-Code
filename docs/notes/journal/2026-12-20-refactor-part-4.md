# 2026-12-20 · The refactor, part 4: one way to refuse, one cycle finder

Spec: [one representation](../../superpowers/specs/2026-12-20-one-representation-design.md).

## What changed

- **A refusal is a class.** `DomainError` (`code_api/errors.py`) holds a code, a status and a sentence. It is
  raised where the rule is, and one handler answers with it. The 34 bare exceptions, about 80 error answers built in
  routes, and the ladders that translated one into the other are gone. `tests/guards/test_refusals.py` holds it.
- **One error body**, `Message`, with `problems` and `items` when there are any. `RefusedOut`, `DraftingFailure` and
  `AssistantFailure` are gone; the web reads every refusal with `api/refusal.ts`.
- **One cycle finder**, `packages/code-graph`. There were three: code-schema's, the weaver's copy, and a recursive
  one in `skeletons.py`.
- **Copies found while there**: the last-operator rule (three places, two sentences) is `accounts/team.py`; "is this
  account still active, with this role" (four) is `access.active`; the batch lock on requests (three) is
  `requests.lock_once`; the cache counters (two) are `rates.py`.

## Decisions made, and why

- **Raising rolls back; returning did not.** A route that returned a 409 inside `transaction.atomic()` committed
  what it had written, so a refused learner request could stay in the queue.
- **The same refusal has the same code everywhere.** Starting a request's draft with a taken id is CA0207, as opening
  one is, not a second sentence under CA0600. A missing track or a lost goal is a 404 (CA0602), not a 409. A caller
  whose role was taken away is CA0102 (403).
- **`code-validation` waits for part 8.** Moving files into a package would remove no copy by itself; the copy is
  `Finding` beside `Problem`, and it goes when the kits are refitted.

## What is next

Part 6, one document: it deletes local drafts and accounts. The parts list is in this directory.
