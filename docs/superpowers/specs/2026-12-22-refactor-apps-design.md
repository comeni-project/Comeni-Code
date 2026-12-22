# Part 10 · Studio split into apps

**Status: agreed with the operator, 2026-12-22.** Part 10 of the [one-representation refactor](2026-12-20-one-representation-design.md)
(N6, N7). Done when **no app imports another's internals, and every fact has one writer**. Sections are
numbered A.

The operator chose real Django apps (A1) and set the bar: *"make sure we still respect the single source
of truth, even when splitting / we are not calling things over and over again / OOP abstractions are good
quality and good interfaces and good api"*, and *"architecture quality is the name here"*. A3 to A5 say how,
each in a form a test can hold. Six reviews read this spec against the code before it was approved; what
they changed is in the journal entry that closes the part.

## A1 · Approaches

- **A, chosen: six Django apps** in place of `studio`: `drafts`, `landing`, `assist`, `review`,
  `requests`, `tracks`. Each owns its models, its rules, its routes, its worker tasks and its migrations.
- **B, rejected: one `studio` app split into folders.** One `models.py` every folder imports, one migration
  history, one `tasks.py` hub: the internals the done-when forbids.
- **C, rejected: stateless service classes in a container** (`DraftService`, injected). A class that holds
  no state is a module with extra syntax; Django's apps already are the unit of wiring. A *stateful* value
  over one record (A4's `Look`) is a different thing and is used.

## A2 · The apps

| App | What it is | Models | From `studio/` |
|---|---|---|---|
| `drafts` | a node being written: its revisions, its state, its log, its checks | `Draft`, `DraftState`, `Asset`, `Revision`, `DraftEvent` | `drafts`, `log`, `ai_origins`, `commons`; the draft routes of `api` and `schemas` |
| `landing` | the content repository: approved drafts land in `main`, and the index follows `main` | `Landing`, `LandingState`, `LandingDraft` | `landing`, `github`, `follow`, `landing_api`, `index_api`, `rebuild_index` |
| `assist` | model help with a draft: proposals, scores, the assistant | `DraftProposal`, `DraftScore`, `AssistantSession`, `AssistantTurn`, `AssistantAction` | `ai_*`, `assistant_*` |
| `review` | a person's review of a submission: answers, verdicts, decisions | `Review`, `Verdict` | `review`, `keys`, `reading`, `review_api`; submit, withdraw, approve, send back, verdict and answer routes |
| `requests` | what learners and skeletons ask for, and its triage | `ContentRequest`, `RequestSubmission`, `RequestDecision`, `SkeletonImport` | `requests`, `request_grouping`, `request_api`, `implementing*`, `skeletons`, `skeleton_api`, `targets`, `titles` |
| `tracks` | connecting text over a route, and named tracks | `RouteBundle`, `ConnectingText`, `TextReviewEvent`, `NamedTrack` | `connecting*`, `tracks*` |

`kits_api` (a read-only list of the pure kits) moves to `content`. Skeletons stay in `requests` because a
skeleton's output is requests; if the app grows past that, `skeletons` becomes its own app above it.

Each app has `models.py`, `services.py`, `api.py`, `schemas.py` and `migrations/`. A module is split by
responsibility, not by length: `drafts` into saving, checks and the index overlay; `ai_drafting` into
asking, running and accepting. The parts are private modules (`drafts/_checks.py`) whose public names
`services` re-exports. URLs, codes, sentences and the JSON the API sends do not change: the one edit route
stays in `drafts` and hands a figure accepted from a proposal to `assist.services`; discard stays in
`drafts`. Content's `goals`, `routes` and `search` routers merge into `content/api.py`. allauth's hooks
(`accounts/adapter.py`, `forms.py`) count as `api.py`: they are the framework calling in.

**Tables point only at apps they need.** `DraftEvent` loses its keys up to `Review` and `Landing`. A review
is closed by one event, an approval or a send back (`review.py:219`, `:604`), so the link is
`Review.decision` (one-to-one, nullable until it is decided), beside its `submission`. An approval's counts
(`answered`, `wrong`, `blocks`) stay on its event: landing's pull request and the draft's log read them, and
both sit below review. Review hands them to `move` as one frozen `Approval` value. `DraftEvent.landing` is read by nothing (`EventOut` leaves it out) and goes;
`LandingDraft` already joins a draft to its batch. *Rejected*: string keys up the graph (a cycle of
migrations, and `drafts` knowing two apps above it).

## A3 · Who may use whom

1. **The graph is declared once**, as `NEEDS` in `tests/guards/test_app_directions.py`: each app and the
   apps it uses, written from what the code needs after A2 (`review` needs `drafts`, `landing`, `assist`;
   `tracks` needs neither `requests` nor `review`). The guard checks it has no cycle (`code-graph`'s finder) and
   that the code imports no edge outside it. A new dependency is a one-line reviewed change, as a new model
   call site is (invariant 7).
2. **An app's public modules are `services` and `schemas`; each public name lives in exactly one.**
   `services` holds rules and exports the app's models (for types and foreign keys; a key is a string,
   `"drafts.Draft"`), refusals and values; `schemas` holds what the API sends. A class that is the domain
   value and is sent as it is (N1.2, content's `RouteOut`, the woven route) is public from `schemas` only,
   and another app's services may use it from there. Another app imports only names in `__all__`. One
   more public module: `accounts.access`, the request's auth, for `api.py` only; `active` (is this member
   still active), which services use, moves to `accounts.services`.
3. **`services`, `models` and `schemas` use only the apps in `NEEDS`; `api.py` is the one free layer.** It
   may import the public modules of any app, so a draft's page can show its landing and what review sent
   back with `drafts` knowing neither. A page's shape declares every part it shows in its own app
   (`DraftOut` holds `drafts.schemas.RequestsOut`) and its route fills the part from the other app; the
   schemas of two apps never import each other. A helper another app's route needs is a constructor on
   the schema (`DraftOut.of(look, …)`, as `MemberOut.of` is).
4. **No `code_api` import inside a function** but in `AppConfig.ready()`; those exist to dodge cycles. A
   third-party import kept lazy on purpose (`litellm`) stays; a standard-library one moves up. A worker
   task is declared beside the rule it runs, in `services` or its private modules, so queueing it needs no
   second module. Every `tasks.py` goes, and `CELERY_IMPORTS` with them.
5. **One registration mechanism: the `AppConfig`.** An app's config names what it adds to the shell: its
   routers and their prefixes, its beat entries, and its contributions to lower apps' hooks
   (`personal = "code_api.learning.services.Evidence"`). `code_api/api.py`, `celery.py` and the hooks read
   `apps.get_app_configs()` and name no app, as Wagtail's hooks do
   ([study](../../notes/research/2026-12-22-cms-patterns.md)). Celery finds tasks with
   `autodiscover_tasks(related_name="services")`, so `services` imports every private module that declares
   a task. `health` becomes an installed app with its own config. A
   task's name is its module path, declared once by the task. `__init_subclass__` registries stay only in
   the pure packages, which have no config.
6. **A lower app that needs something from a higher one declares an abstract class**; the higher app
   implements it and names the class in its config. `accounts.services.Personal` says what a person's
   export holds and what forgetting them deletes; `learning.services.Evidence` implements it. An account's
   export and its anonymising ask every registered `Personal`; `accounts` names no app.

The cycles outside Studio go by these rules: **accounts ↔ learning** by rule 6; **ai ↔ content** by
moving goal suggestion, a feature, into `content/goals.py` (its route today), leaving `ai` the gateway;
**ai ↔ jobs** by putting `ai` above `jobs`. `jobs` is the state machine and knows no site:
`jobs.lifecycle.claim(job, runs=…)` takes `runs`, required. `ai.services.claim(job, *, calls=None)` is the
one way a model run is claimed, its bound from its kind's calls (or `calls`) and its site's timeout
(`time_for` moves beside it). The seven claim sites use it; drafting passes `calls=2 * rounds + 2`.

## A4 · One source of truth, no work twice

**Every model's state has one writer, in its own app, and the guard holds it.** Today callers set a
state by hand and record its log apart: a draft's (`review._move` `review.py:166`, `landing.mark_landed`
`landing.py:543`, `drafts.discard` `drafts.py:454`), a landing's (six places in `landing.py`), a connecting
text's (`tracks.py:81,115,152,158`, `connecting.py:197`; its `TextReviewEvent` in three), a request's log
(three places, two of them moves that keep the state). The models differ: a draft has a log of events, a
landing has none, a job's state is worked out from its deadline, a bundle's is its job's. So what is
uniform is the rule, not a class forced over all of them (*rejected*: one generic `Machine` in
`code_api/states.py`; a fifth review found it fits one model in five without special cases):

- **The draft**: a table of moves keyed by name (`submit`, `withdraw`, `approve`, `send_back`, `unapprove`,
  `discard`, `land`, `landed`), each with the states it starts from, the state it leaves and the event it
  logs; `open` is the creating move, which writes `OPENED`. REJECTED, never written, goes, and `log.AFTER`
  (which `replay` uses) is derived from the table, not kept beside it.
  `drafts.services.moving(draft, move)` locks the draft and checks its state only (a discarded draft is
  refused first, as today), and yields a `Move`: `move.look`, a `Look` built from the locked row, and
  `move.done(by=…, reason="", self_approved=False, approval: Approval | None = None, revision=None)`,
  which writes the state and its event in the same transaction and returns the event
  (`Review.decision` takes it). The event's revision is the look's unless `revision=` is given (`landed`
  logs each entry's). Leaving the block without `done` raises. `moving_all(drafts, move)` locks several,
  ordered by key, for a landing.
- **The landing**: one writer in `landing`, `_set(landing, state, **fields)`, its row fields named
  (`pull_number`, `merge_commit`, `reason`). A worker step that may find nothing to do asks
  `landing.may(state)` and returns quietly, as today.
- **The connecting text**: one writer in `tracks`, `_reviewed(text, action, *, by)`, which writes its
  `TextReviewEvent` when the action has one; a rewrite's start (`rewrite`), its answer (`rewritten`) and
  its failure (no event, back to ready or pending) are actions of it with `by=None` for the model's. One
  more, `_generated(bundle, texts)`, for a bundle's generated texts, logged as today (not at all). A bundle has no state of its own: `by_hand` is a plain field.
- **The request**: `requests.services.open(…)` is the one way a request is made (today `intake`,
  `requests.create` and `skeletons.send`, which skips grouping and the live-title rule), and
  `_decided(item, action, *, expected, …)` is the one writer of its state and its log, a move that keeps
  the state included (`set_region`, `assign`). It locks the rows a decision touches ordered by key.
- **The proposal's outcome**: one writer in `assist` for `DraftProposal.outcome`, `_accepted` and
  `_discarded` (today three places, two of them the same accept code).
- **The job**: `jobs.lifecycle`, as in part 9.
- **Refusals keep today's order.** `moving` checks only the state; every other check stays the caller's,
  in the order it has today (submit: state, then revision `Stale`; approve and send back: state, judge,
  then `NotSubmittedRevision`; a request: role, lock, version, state). Nothing a client sees changes.
- **The guard holds it statically**: a write of a writer's field (`x.state = …`, a tuple target such as
  `x.state, x.reason = …`, `state=` in `create` or `update`) appears only in its declared writer.
  `WRITERS` (beside `NEEDS`) is keyed by model and field: `(Draft, state)`, `(DraftProposal, outcome)`,
  and the rest above.
- **A table is queried and written only by its own app.** `drafts.services` hands out what others need:
  `lock(draft)`, `in_state(*states) -> QuerySet`, `latest(draft)`, a draft's events of a kind; no app
  follows a related manager into another app's table (`draft.revisions`, `draft.events`, `user.evidence`).

**A rule has one home.** Who may judge what they wrote (invariant 5) is one function,
`accounts.services.judging(by, wrote: bool) -> Judging`: `OTHER`; `OWN`, an operator approving their own
work, which needs a stated reason (`Judging.needs_reason`); or `REFUSED`, with why (role too low, a
contributor). Review (today `_judge`, `review.py:141`, and again inline in `queue`, `:455`, which filters
on it) and tracks (`tracks.py:72-77`) use it and raise their own refusals, so every sentence stays.
`RequestError` (CA0600), which tracks borrows from requests, moves to `code_api/errors.py`, so
`tracks` does not need `requests`. Review asks `landing.services` whether a draft is
landing (today it reads `LandingDraft` itself, `review.py:203`).

**One request computes each thing once.** `drafts.services.Look(draft)` is the value over one draft for
one request: its latest revision, node, problems, contributors and checks, each worked out on first use
and kept. Today a draft's page asks for the latest revision three times (`api.py:113`, `drafts.py:212`,
`:226`), and checks, checklist and verify each load the index and run the graph rules again
(`drafts.py:530`). A read takes a `Look`; a move builds its `Look` from the locked row inside `moving()`,
so nothing it checks is stale. Review's `Reading` holds a `Look` (composition, not a subclass) with
review's keys and answers and assist's scores (`assist.services.scores(looks)`, in one query).
`drafts.services.looks(drafts)` shares one index snapshot and one set of live nodes across its rows.

**A list costs the same for one row as for many, by construction.** A service that lists takes a
QuerySet and applies its prefetches once (`Prefetch(…, to_attr=…)`), and its rows read what was
prefetched, so one row and a thousand run the same code. A service another app asks about rows takes
many and answers for all: `landing.services.live(drafts) -> dict[Draft, Landing]`,
`review.services.sent_back(drafts) -> dict[Draft, SentBack]`, `drafts.services.looks(drafts)`. A caller
with one row passes one. The four lists that ask per row today are rebuilt on this: the drafts list, the
review queue (and `review_api`'s second `contributors`), the drafts ready to land, the landings list.
Each gets a test in the shape of `test_job_budgets.py` (one row, then four, the same count); the budgets
in `test_studio_budgets.py` keep their numbers or go lower; a draft's page gets one.

## A5 · Interfaces

- **Services take domain values and return them.** Models, the code-schema classes, a `Look`, small
  frozen dataclasses (`Saved`), and a value class sent as it is (A3.2). Never a request body (an `…In`): `ai_drafting.create(draft, body: CreateProposalIn)`
  becomes `assist.services.ask(look, target, kind, instruction, *, request_id, by)`. Never a request or a
  status. Refusals are `DomainError`s, one class per code, raised in the app that refuses.
- **`api.py` resolves ids; services take models.** Each app has one `get(public_id)` (and one locked
  form), used by its routes and by other apps' routes. A service receives the row and an expected version
  (`expected=`), never an id to fetch, and never fetches a row it was given (today `implementing.start`
  fetches its request twice, `implementing.py:84`, `:91`; `landing.start` takes ids).
- **One function does one thing.** A boolean that switches behaviour becomes two functions
  (`implementing.assign(…, reviewing: bool)` becomes `assign_author` and `assign_reviewer`); a function
  that branches on who is asking becomes two (`review.send_back` today also takes back an approval:
  `send_back` and `unapprove`). `log.record` keeps only what a draft's log holds (A2).
- **A record's behaviour is its model's.** A property or method for what one row says (a proposal's word,
  a draft's open check); a function in `services` for a rule over several rows or apps. No stateless
  helper class stands beside a model; a value over one row for one request (`Look`) is allowed.
- **`__all__` is the interface**, at the top of each `services.py`, under a docstring that says what the
  app is for. Everything else is private and may change without telling anyone.
- **`api.py` has no rules**: it reads the request, resolves ids, calls one service and returns its schema.
  A rule found in a route moves to its app (request intake in `request_api.py`, the last-operator rule
  in `accounts/api.py`).

## A6 · The guard

`tests/guards/test_app_directions.py`, each check watched failing on today's tree:

- `NEEDS` has no cycle, and every import between apps is an edge of it, from a public module and a name
  in its `__all__` (A3.1–3), `api.py` and allauth's hooks excepted from the edges;
- **a table is used only by its own app (A4)**, as two partial checks whose union is the honest claim,
  like `purity.py`'s. Statically: no `.objects` on another app's model, and no related manager into
  another app's table, matched by its `related_name` (so a manager with none is missed). At run time,
  for the whole suite, a `connection.execute_wrapper` checks **writes only** (INSERT, UPDATE, DELETE,
  `SELECT … FOR UPDATE`, taken as `select_for_update(of=("self",))` so it names one table) on their target
  table against the innermost `code_api` frame, exempting
  Django's deletion collector (a cascade or `SET_NULL` is the database keeping its keys), migrations and
  `tests/`. Reads and joins (`select_related`, a `Prefetch` handed over, a QuerySet run where it is read)
  are left to the static check;
- **each model's state is written only in its writer (A4)**, by `WRITERS`;
- no `code_api` import inside a function but `AppConfig.ready()` (A3.4);
- `code_api/api.py`, `celery.py` and the hooks name no app (A3.5).

## A7 · Migrations and the local database

Models change app, so their tables are new. Nothing is hosted and there is no development data to keep:
the six apps get one fresh `0001_initial` each, `studio` and its migrations go, part 9's data migrations
and their test go with them, and **the local database is dropped and rebuilt** with the fixture index.
`accounts`, `ai`, `content`, `jobs` and `learning` keep their migrations; none points into `studio`.

## A8 · Order of work

One app at a time, lowest first, each a green commit: `drafts` (its moves,
`Look` and its split), `landing`, `assist`, `review`, `requests` (with `open`), `tracks`; then the apps
outside Studio and their cycles; then the registrations and the guard. Until an app moves, `studio` calls
the new services of the apps already moved. Each step regenerates the `0001_initial` of every app it
touches and drops and rebuilds the local database, so `makemigrations --check` passes at every commit;
`studio`'s migrations shrink as it empties and go with its last model. Tests move with their app's imports
(63 files import `code_api.studio`).

*Estimate*: six to seven sessions (the writers, `Look`, the four lists and the run-time guard included); past double, stop and say so.

## A9 · Not in this

No new feature, no change to a URL, a code, a sentence or what a page shows. `openapi.json` changes only in
its operation ids, which name the module; the web regenerates its types and changes no code. `content`
keeps its name. The web's Studio rail is part 11. The pure packages are not touched.

## A10 · Builder's calls

- `NEEDS` itself, written from the code after A2, so long as it has no cycle and each edge is used.
- How each module splits by responsibility (A2), and the private modules' names.
- Task names follow their module (A3.5); nothing is queued in a hosted broker.
