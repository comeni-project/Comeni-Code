# Part 10 · Studio split into apps — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `code_api.studio` becomes six Django apps (`drafts`, `landing`, `assist`, `review`, `requests`,
`tracks`); every app is used only through its public modules, every model's state has one writer, and
no request computes a thing twice.

**Architecture:** One app at a time, lowest first, each a green commit; `studio` calls the moved apps'
services until it is empty. The guard comes first, scoped to the apps moved so far, and covers all of
them at the end. Each step regenerates the fresh `0001_initial` of the apps it touches and rebuilds the
local database.

**Tech Stack:** Django 6, Django Ninja, Celery, Postgres, pytest.

**Spec:** `docs/superpowers/specs/2026-12-22-refactor-apps-design.md` (A1–A10). Read it first; this plan
does not repeat its reasons.

## Global Constraints

- No change to a URL, a code, a sentence, a JSON field or what a page shows (A9). `openapi.json` changes
  only in operation ids; run `npm run api-types` and change no web code.
- Refusals keep today's order (A4): `moving` checks only the state; every other check stays the caller's.
- No `code_api` import inside a function but in `AppConfig.ready()`; third-party lazy imports stay (A3.4).
- Public modules: `services`, `schemas`, and `accounts.access` for `api.py` only; each public name in
  exactly one module, listed in `__all__` (A3.2).
- A module is split by responsibility, not length; private modules start with `_` (A2).
- Every list costs the same queries for one row as for four (A4).
- The local database is dropped and rebuilt at each migration change:
  `docker compose exec postgres dropdb -U code code && docker compose exec postgres createdb -U code code`
  then `uv run python apps/api/manage.py migrate` and `rebuild_index --root tests/fixtures/salmon`
  (check the role and database names in `.env` first).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A landing that merges several drafts: all of them move to landed in one transaction, locked by key, and
   a second worker sees nothing to do.
2. An operator taking back an approval (`unapprove`) is refused on a submitted draft, and a reviewer's
   `send_back` is refused on an approved one, each with today's refusal.
3. Forgetting an account deletes its evidence through `Personal`, and its export still holds the evidence,
   with `learning` named nowhere in `accounts`.
4. A draft's page, after the split, asks for its latest revision once and loads the index once.
5. A worker task declared in a private module is still found by Celery (it runs when queued).

---

### Task 1: The guard, scoped to moved apps

**Files:**
- Create: `tests/guards/test_app_directions.py`, `tests/guards/apps.py` (NEEDS, WRITERS, the scan)

**Interfaces:**
- Produces: `NEEDS: dict[str, set[str]]`, `WRITERS: dict[tuple[str, str], str]` ((model, field) → dotted
  writer function), `MOVED: set[str]` (apps the guard holds; grows each task), `scan(root) -> Findings`.

- [ ] **Step 1: Write the tests**, each over the apps in `MOVED` plus the outside apps once Task 8 adds them:
  `test_needs_has_no_cycle` (via `code_graph`'s cycle finder), `test_every_import_between_apps_is_an_edge`,
  `test_only_public_names_are_imported`, `test_no_code_api_import_inside_a_function`,
  `test_no_query_on_another_apps_table` (`.objects` and related managers by `related_name`),
  `test_a_state_is_written_only_by_its_writer` (attribute and tuple targets, `state=` in create/update),
  `test_the_shell_names_no_app` (`code_api/api.py`, `celery.py`).
- [ ] **Step 2: Watch every test fail on today's tree** with `MOVED = {"studio"}` mapped as one app per
  module group of A2. Expected: each test lists findings (the 16 in-function imports, `log.py:7`, the
  hand state writes). Record the counts in the ledger. Then set `MOVED = set()` so the suite is green.
- [ ] **Step 3: Commit** `test(guards): apps use one another only through their public modules`.

### Task 2: `drafts`

**Files:**
- Create: `apps/api/src/code_api/drafts/{__init__,apps,models,services,_saving,_checks,_overlay,_moves,_look,api,schemas}.py`, `drafts/migrations/0001_initial.py`
- Move: `studio/drafts.py`, `log.py`, `ai_origins.py`, `commons.py`, the draft routes of `api.py` and their schemas
- Test: `apps/api/tests/test_draft_moves.py`, `test_draft_look.py`; existing `test_drafts*.py`, `test_draft_*.py`, `test_review_log.py` change imports only

**Interfaces:**
- Produces (in `drafts.services.__all__`): `Draft`, `Revision`, `Asset`, `DraftEvent`, `Approval`
  (frozen: `answered: int`, `wrong: int`, `blocks: int`), `Look`, `Move`,
  `get(public_id) -> Draft`, `lock(draft) -> Draft`, `in_state(*states) -> QuerySet[Draft]`,
  `latest(draft) -> Revision`, `events(draft, *kinds) -> list[DraftEvent]`,
  `moving(draft, move: str) -> ContextManager[Move]`, `moving_all(drafts, move) -> ContextManager[list[Move]]`,
  `looks(drafts) -> dict[Draft, Look]`, `save`, `check`, `open_existing`, `open_new`, `discard`, every refusal.
- `Move.look: Look`; `Move.done(*, by, reason="", self_approved=False, approval: Approval | None = None, revision: int | None = None) -> DraftEvent`.
- `Look(draft)`: `.revision`, `.node`, `.problems`, `.contributors`, `.checks` — each computed once.
- `MOVES: dict[str, MoveRule]` with `MoveRule(starts: frozenset[str], leaves: str, logs: str)` for `open`,
  `submit`, `withdraw`, `approve`, `send_back` (starts submitted), `unapprove` (starts approved, logs
  `sent_back`), `discard`, `land` (approved → approved, logs `landing`), `landed`. `AFTER` is derived.

- [ ] **Step 1: Write the failing tests.**
  - `test_each_move_starts_only_from_its_states`: for every move, `moving(draft_in_wrong_state, move)`
    raises `WrongState` (or `Discarded` for a discarded draft, first).
  - `test_done_writes_the_state_and_its_event_together`: after `done`, `draft.state == MOVES[m].leaves`
    and the last event's kind is `MOVES[m].logs`, revision the look's.
  - `test_leaving_without_done_raises` and writes nothing.
  - `test_unapprove_logs_sent_back_and_send_back_refuses_an_approved_draft`.
  - `test_after_is_derived_from_the_moves` (`replay` of every event gives today's states).
  - `test_a_look_asks_for_the_latest_revision_once` (CaptureQueriesContext: one `drafts_revision` select
    across `.revision`, `.node`, `.contributors`, `.checks`), and `test_checks_load_the_index_once`.
  - `test_looks_share_one_index_snapshot` (two drafts, one read of the live build).
- [ ] **Step 2: Run them**: `uv run pytest -q apps/api/tests/test_draft_moves.py apps/api/tests/test_draft_look.py`. Expected: import errors (no `code_api.drafts`).
- [ ] **Step 3: Create the app** (`label = "drafts"`, in `INSTALLED_APPS`), move the models (`DraftEvent`
  without `review`/`landing`), write `_moves.py` (`MOVES`, `moving`, `moving_all` locking by `pk` with
  `select_for_update(of=("self",))`), `_look.py`, split `drafts.py` into `_saving.py`, `_checks.py`,
  `_overlay.py`; `services.py` re-exports. `log.record`'s `review`/`landing` arguments go; `discard` uses
  `moving`. `studio` keeps working by importing `code_api.drafts.services`.
- [ ] **Step 4: Migrations**: delete `studio/migrations/*`, run `makemigrations drafts studio`, rebuild the
  local database (Global Constraints). Expected: `makemigrations --check --dry-run` says no changes.
- [ ] **Step 5: Draft routes** move to `drafts/api.py`, the draft page's schemas to `drafts/schemas.py`
  with `DraftOut.of(look, *, landing, requests)` and `drafts.schemas.RequestsOut`; the route fills
  `landing` and `requests` from `studio`'s services for now. Add `test_a_drafts_page_budget` to
  `test_studio_budgets.py` (the count today or lower) and `test_the_drafts_list` to `test_job_budgets.py`
  in its one-then-four shape.
- [ ] **Step 6: Run**: `uv run pytest -q apps/api/tests` and `uv run mypy`. Expected: all pass. Add
  `drafts` to `MOVED`; the guard passes.
- [ ] **Step 7: Commit** `refactor(drafts): a draft is its own app, its state moved by one table`.

### Task 3: `landing`

**Files:** Create `code_api/landing/…` (models, services, `_batch`, `_github`, `_follow`, api, schemas,
`management/commands/rebuild_index.py`, migrations). Move `landing.py`, `github.py`, `follow.py`,
`landing_api.py`, `index_api.py`. Test: `test_landing_*.py`, `test_job_budgets.py`.

**Interfaces:**
- Produces: `Landing`, `LandingDraft`, `LandingState`, `get`, `live(drafts) -> dict[Draft, Landing]`,
  `may(landing, state) -> bool`, `start(drafts: list[Draft], *, by) -> Landing`, `ready() -> list[Ready]`,
  `close`, refusals; tasks `watch_landings`, `follow_main`, `run_landing` declared in `_batch.py`/`_follow.py`.
- Consumes: `drafts.services.moving_all(drafts, "land"|"landed")`, `latest`, `events(draft, "approved")`.

- [ ] **Step 1: Failing tests**: `test_landing_state_is_written_only_by_set` (guard's WRITERS for
  `(Landing, state)` → `_set`); `test_landed_moves_every_draft_in_one_transaction` (Review Focus 1: two
  drafts, both landed, one `landed` event each, a second `mark_landed` returns 0);
  `test_the_ready_list` and `test_the_landings_list` in `test_job_budgets.py` (one then four rows, same count).
- [ ] **Step 2: Run**; Expected: fail (no app; ready asks per row).
- [ ] **Step 3: Build**: one writer `_set(landing, state, **fields)` for the six writes; `start` takes
  drafts (the route resolves ids through `drafts.services.get`); `ready` prefetches through `looks`;
  `live` answers for many; the approval counts come from the APPROVED event. Docstring of `services`:
  "the content repository: approved drafts land in main, and the index follows main".
- [ ] **Step 4: Migrations and database** as Task 2 Step 4.
- [ ] **Step 5: Run** `uv run pytest -q apps/api/tests` and mypy; add `landing` to `MOVED`. Commit
  `refactor(landing): the content repository is its own app`.

### Task 4: `assist`

**Files:** Create `code_api/assist/…` (`_asking`, `_running`, `_accepting`, `_assistant`, `_replay`, api,
schemas, models, services, migrations). Move every `ai_*.py` and `assistant_*.py`. Test: `test_ai_drafting*.py`,
`test_ai_assistant.py`, `test_ai_api.py`, `test_ai_replay.py`, `test_ai_origins.py`.

**Interfaces:**
- Produces: `DraftProposal`, `DraftScore`, `AssistantSession`, `AssistantTurn`, `AssistantAction`,
  `ask(look, *, target, kind, instruction, request_id, by) -> DraftProposal`, `accept`, `discard`,
  `scores(looks) -> dict[Draft, list[DraftScore]]`, `save_figure`, `check_figure`, `send_turn`; task `run_proposal`.
- Writers: `(DraftProposal, outcome)` → `_accepting._accepted` / `_discarded` (today `ai_drafting.py:603,630,715`).

- [ ] **Step 1: Failing tests**: `test_ask_takes_no_request_body` (signature has no Ninja `Schema`
  parameter: inspect `ask`); `test_outcome_is_written_only_by_its_writers` (guard); `test_scores_for_many_drafts_is_one_query`.
- [ ] **Step 2: Run**; Expected: fail.
- [ ] **Step 3: Build**; the drafts edit route hands a figure proposal to `assist.services`; ai_api's use
  of `api.draft_out` becomes `DraftOut.of`. Claims still use `jobs.lifecycle.claim` until Task 8.
- [ ] **Step 4: Migrations and database.** **Step 5: Run** tests and mypy; add `assist` to `MOVED`; commit
  `refactor(assist): model help with a draft is its own app`.

### Task 5: `review`

**Files:** Create `code_api/review/…` (models, services, `_moves`, `_sheet`, `_queue`, `_keys`, `_reading`,
api, schemas, migrations). Move `review.py`, `keys.py`, `reading.py`, `review_api.py`, the submit/withdraw/
approve/send back/verdict/answer routes. Create `accounts.services.judging`. Test: `test_review*.py`,
`test_studio_budgets.py`, `test_job_budgets.py`.

**Interfaces:**
- Produces: `Review` (with `decision = OneToOneField(DraftEvent, null=True)`), `Verdict`, `Reading`
  (holds a `Look`, review's keys and answers, `assist.services.scores`), `submit`, `withdraw`, `approve`,
  `send_back`, `unapprove`, `sent_back(drafts) -> dict[Draft, SentBack]`, `queue(by) -> list[Queued]`,
  `review_of`, `answer`, `set_verdicts`.
- `accounts.services.judging(by, wrote: bool) -> Judging` (enum `OTHER`, `OWN`, `REFUSED`; `.needs_reason`; `.why`).

- [ ] **Step 1: Failing tests**: `test_judging_has_three_outcomes` (author, operator on own work, reviewer
  on own work → REFUSED); `test_unapprove_and_send_back_are_two_functions` (Review Focus 2, today's
  refusals and codes); `test_a_reviews_decision_is_the_event_that_closed_it`;
  `test_the_review_queue` in `test_job_budgets.py`; existing `test_the_queue` keeps 13 or fewer.
- [ ] **Step 2: Run**; Expected: fail.
- [ ] **Step 3: Build**: every state change through `drafts.services.moving`; checks in today's order
  (submit: state, revision `Stale`; approve and send back: state, `judging`, `NotSubmittedRevision`);
  `withdraw` asks `landing.services.live`; the queue uses `looks`, `judging` and one prefetch; the
  queue route stops asking for contributors again.
- [ ] **Step 4: Migrations and database.** **Step 5: Run**; add `review` to `MOVED`; commit
  `refactor(review): a review is its own app; one rule for judging your own work`.

### Task 6: `requests`

**Files:** Create `code_api/requests/…` (models, services, `_intake`, `_decisions`, `_grouping`,
`_implementing`, `_skeletons`, `targets`, api, schemas, migrations). Move `requests.py`,
`request_grouping.py`, `request_api.py`, `implementing*.py`, `skeletons.py`, `skeleton_api.py`,
`targets.py`, `titles.py`. Test: `test_requests.py`, `test_request_api.py`, `test_implementing.py`,
`test_skeletons.py`, `test_m7_*.py`.

**Interfaces:**
- Produces: `ContentRequest`, `RequestSubmission`, `RequestDecision`, `SkeletonImport`,
  `open(title, description, kind, *, earlier=None) -> tuple[ContentRequest, bool]` (the one maker; it
  schedules grouping), `get(public_id)`, `decide(item, action, *, expected, by, …)`, `set_region(item, region, *, expected, by)`,
  `assign_author(item, user, *, expected, by)`, `assign_reviewer(…)`, `start_implementing(item, *, expected, by)`;
  writer `_decided(item, action, *, expected, …)` for `(ContentRequest, state)` and every `RequestDecision`.
- `RequestError` moves to `code_api/errors.py` (code CA0600 unchanged).

- [ ] **Step 1: Failing tests**: `test_a_skeleton_makes_its_requests_through_open` (they get a grouping job
  and the live-title rule holds); `test_every_decision_is_written_by_one_writer` (guard);
  `test_services_take_the_row` (`start_implementing` issues one select of the request, not two).
- [ ] **Step 2: Run**; Expected: fail.
- [ ] **Step 3: Build**: intake's rules leave the route; routes resolve ids and versions; `lock_once`
  becomes the writer's ordered lock.
- [ ] **Step 4: Migrations and database.** **Step 5: Run**; add `requests` to `MOVED`; commit
  `refactor(requests): requests are their own app, made by one function`.

### Task 7: `tracks`, and `studio` goes

**Files:** Create `code_api/tracks/…`; move `connecting*.py`, `tracks*.py`; delete `code_api/studio/`.
Test: `test_connecting.py`, `test_tracks.py`, `test_m7_*.py`.

**Interfaces:**
- Produces: `RouteBundle` (`by_hand` plain field), `ConnectingText`, `TextReviewEvent`, `NamedTrack`,
  `request(goals) -> RouteBundle`, `review_text`, `rewrite`, `publish`, `eligible`; writers
  `_reviewed(text, action, *, by)` and `_generated(bundle, texts)` for `(ConnectingText, state)`.

- [ ] **Step 1: Failing tests**: `test_a_rewrite_is_actions_of_the_one_writer` (start, answer, failure);
  `test_tracks_needs_neither_requests_nor_review` (guard's NEEDS).
- [ ] **Step 2: Run**; Expected: fail.
- [ ] **Step 3: Build**; tracks uses `accounts.services.judging`. Remove `studio` from `INSTALLED_APPS`
  and the tree.
- [ ] **Step 4: Migrations and database.** **Step 5: Run** the whole suite; add `tracks`; commit
  `refactor(tracks): connecting text is its own app; studio is gone`.

### Task 8: The apps outside Studio

**Files:** Create `services.py` in `accounts`, `jobs`, `ai`, `content`, `learning`; merge `ai/goals.py`
into `content/goals.py` and content's routers into `content/api.py`; move `kits_api` to `content`.

**Interfaces:**
- `accounts.services`: `User`, roles, `active`, `judging`, `Personal` (abstract: `export(user) -> dict`,
  `forget(user) -> None`), `export(user)`, `anonymise(user)`.
- `learning.services.Evidence(Personal)`.
- `ai.services.claim(job, *, calls: int | None = None) -> bool`, `time_for(site, calls)`; `jobs.lifecycle.claim(job, *, runs)` with `runs` required.

- [ ] **Step 1: Failing tests**: `test_forgetting_an_account_deletes_its_evidence_through_personal` and
  `test_an_export_holds_the_evidence` (Review Focus 3; `accounts` imports no `learning`);
  `test_a_run_is_claimed_through_ai` (all seven sites; `jobs` imports no `ai`); add the outside apps to `MOVED`.
- [ ] **Step 2: Run**; Expected: fail. **Step 3: Build.** **Step 4: Run** suite and mypy. Commit
  `refactor: the apps outside Studio have services, and their cycles go`.

### Task 9: Registration, the run-time guard, docs

**Files:** `code_api/api.py`, `celery.py`, `config/settings.py`, each `apps.py`; `health/apps.py`;
`tests/conftest.py` (the write guard); `CLAUDE.md` (layout), journal entry `docs/notes/journal/2026-12-22-refactor-part-10.md`.

**Interfaces:**
- Each `AppConfig`: `routes: tuple[tuple[str, str], ...]` (prefix, dotted router), `beat: dict[str, dict]`,
  `personal: tuple[str, ...]`. `code_api/api.py` mounts every installed app's `routes` in `INSTALLED_APPS` order.

- [ ] **Step 1: Failing tests**: `test_the_shell_names_no_app`; `test_a_task_in_a_private_module_is_found`
  (Review Focus 5: `celery.current_app.tasks` holds every task name); `test_every_write_comes_from_its_app`
  (the `execute_wrapper` over one Studio flow, planted cross-app write watched failing).
- [ ] **Step 2: Run**; Expected: fail.
- [ ] **Step 3: Build**: move every task into its app's services or private module, delete every
  `tasks.py` and `CELERY_IMPORTS`, `autodiscover_tasks(related_name="services")`, beat from configs,
  `health` installed; the write guard as an autouse session fixture (writes only, innermost `code_api`
  frame, deletion collector, migrations and `tests/` exempt).
- [ ] **Step 4: Export the API** (`export_openapi_schema …`), `npm run api-types`, web lint/typecheck/test
  unchanged. Run everything CI runs and `ops/stack-check.sh` on a built stack.
- [ ] **Step 5: Docs**: `CLAUDE.md`'s layout (under 300 lines), the journal entry. Commit
  `refactor: apps register what they add; the write guard; docs`.
