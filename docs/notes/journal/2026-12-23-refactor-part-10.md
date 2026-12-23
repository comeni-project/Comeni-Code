# 2026-12-23 · The refactor, part 10: Studio split into apps

Branch `refactor/apps`, stacked on `refactor/jobs` (#584). [Spec](../../superpowers/specs/2026-12-22-refactor-apps-design.md),
[plan](../../superpowers/plans/2026-12-22-refactor-apps.md). The spec was read by six fresh reviews before it was
approved; each found real problems, and the design changed with each (see its A4).

## Done

- **Six apps in place of `studio`**: `drafts`, `landing`, `assist`, `review`, `requests`, `tracks`, each with its
  models, `services` (its interface, `__all__`), `schemas`, `api`, migrations. `studio` is gone. The apps outside Studio
  (`accounts`, `ai`, `content`, `jobs`, `learning`, `health`) have services too.
- **A declared graph** (`tests/guards/apps.py`, `NEEDS`) with no cycle; the three cycles outside Studio went:
  accounts ↔ learning by `accounts.services.Personal` (learning implements it), ai ↔ content by moving goal suggestion
  to content, ai ↔ jobs by `ai.services.claim` (jobs' claim takes a bound).
- **One writer per state**: a draft's moves (`drafts.services.MOVES`, `moving`, `Move.done`), a landing's `_set`, a
  connecting text's `_reviewed` and `_generated`, a request's `_decided` (made only by `open_request`), a proposal's
  outcome, a job's lifecycle. Who may judge their own work is `accounts.services.judging`, used by review and tracks.
- **No work twice**: `drafts.services.Look`, one request's view of a draft; `looks()` and the batch services
  (`landing.live`, `review.sent_back`, `assist.scores`, `drafts.last_events`) make every list cost the same for one row
  as for four, each held by a test; a request reads the live build once. Budgets came down (the checklist 24 → 7
  queries, a review 22 → 13).
- **One registration**: each `AppConfig` names its routes, beat entries and hooks (`draft_parts`, `personal`);
  `code_api/api.py` and `celery.py` name no app. Every worker task sits beside its rule; `tasks.py` files and
  `CELERY_IMPORTS` are gone.
- **The guard, two partial checks**: statically (imports along the graph and from public names only, no `code_api`
  import inside a function, no query or related manager into another app's table, each state written only by its
  writer) and at run time (`apps/api/tests/writes.py`: every write in the suite against its table's app). Each was
  watched failing: on the tree before (4 edges, 121 private imports, 17 in functions, 21 table reads, 24 writes) and
  with a planted write.

## Decisions made, and why

The rulings are in the spec's A4–A10 and the plan's ledger; the ones a reader should know:

- A draft's page gets parts other apps know through `DraftPart` hooks, so `DraftOut.of(draft)` is one composition
  (spec A3.3's "the route fills it" would have been repeated in every route).
- Services take domain values: `assist.services.ask(draft, Ask, by=)`, a frozen `Ask`; routes resolve ids.
- Refusals keep today's order; `moving` checks only the state. An unknown landing id with landing unconfigured now
  says "no such draft" first (a double fault).
- A skeleton's stub with a live request's title joins that request, as every maker now does.
- Generic related names were renamed (`connecting_texts`, `batch_entries`, assist's score keys hidden), since the
  static guard matches managers by name.

## Left for later

- `requests.services.decide` and `set_region` still take an id and a version (they lock two rows in order); the
  assistant's functions still return its response schemas. Both were noted for the final review.
- The journal holds seven entries: compact it (docs/notes/compaction.md).

Next: part 11, the web.
