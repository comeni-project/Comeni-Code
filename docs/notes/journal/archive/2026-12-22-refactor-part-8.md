# 2026-12-22 · The refactor, part 8: kits

Branch `refactor/kits`, stacked on `refactor/editing` (#580). [Spec](../../superpowers/specs/2026-12-22-refactor-kits-design.md),
[plan](../../superpowers/plans/2026-12-22-refactor-kits.md), [study](../research/2026-12-22-cms-patterns.md).

## Done

- **A figure kit is one class** (`code_figures/kit.py`, `FigureKit`): its schema read once, starter, codes, checks,
  derivation and tasks; nine modules' functions moved into their classes. `COMPONENTS` and the hand-kept `CODES` went.
- **A problem kit and a question kit are each one class** (`Kit`, `QuestionKit`), registered as defined. Tests alter a
  kit with `tests/altered.py`. The builder lists kits by name.
- **A dry run**: `POST …/edits` with `dry_run` runs the save's path, storing and locking nothing, and answers
  `CheckedOut`: whether the save would go, its problems, the edit's figure as far as it reads (drawn while its alt text
  still refuses it) and the problem with its sample. An AI figure proposal is checked, not consumed. A figure's
  problems name their field. `GET /api/studio/figure-kits` serves each kit.
- **The composer and the problem tab ask the server**, 500 ms after typing stops, one request in flight, as Wagtail's
  live preview does; the last good drawing stays while a copy is refused. About 1,500 lines of TypeScript checks and
  derivations went; types stay generated. The web's tests read `tests/fixtures/figures/served.json`, which Python writes.
- **A guard**, `tests/guards/test_no_browser_checks.py`, watched failing on the tree before (39 lines).

## Decisions made, and why

- **A dry run answers a check (200), not a refusal**, so an interactive figure draws before its alt text exists.
- **Two records per kit**: the page's drawing (`figures/registry.ts`) and Studio's task words (`composer/kits.ts`), so
  a learner downloads no Studio words.
- **A dry run locks nothing**: a check while typing never queues behind a save; the stale check still applies.
- **Save problem waits for the server** to say the text would save.

## Left for later parts

- Parts 9–11 take from the study: one `Job` with Django's four states and an explicit *stuck* (9), apps that register
  their own routers and rail entries (10), one control per kind of field (11).

Next: part 9, jobs.
