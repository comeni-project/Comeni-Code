# The refactor, part 8: kits — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.
> Steps use checkbox (`- [ ]`) syntax.

**Goal:** a figure kit and a problem kit are each one Python class; the composer and the problem tab ask the server by
a dry run of the edit they would save; the browser's figure checks and derivations are gone.

**Architecture:** `code_figures/kit.py` (`FigureKit`) and `code_problems/kit.py` (`Kit`) become abstract classes, each
kit a subclass registered as it is defined; module functions move into methods with the same call signatures, so
callers change only where they named `COMPONENTS`. `EditIn.dry_run` makes `drafts.save` answer a `CheckedOut` and
store nothing. The web keeps generated types, one record per kit, and asks.

**Tech Stack:** Python 3.14, Django Ninja, TypeScript 7, React, TanStack Query, vitest.

**Spec:** `docs/superpowers/specs/2026-12-22-refactor-kits-design.md` (K1–K8). Branch `refactor/kits`, stacked on
`refactor/editing` (#580).

## Global Constraints

- `packages/` stays pure; the guards stay green, the part 7 guard included.
- Codes never change meaning; every code a kit raises stays declared in `diagnostics.yml`.
- No change to what a learner sees (K8). The composer still draws an interactive figure before its alt text exists.
- Debounce 500 ms; one dry run in flight per working copy; a newer copy replaces a queued one.
- After any API change: export `openapi.json`, then `npm run api-types` (and `npm run figure-types` for figure types).
- Commits `refactor(…): …`, ending `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **A figure with no alt text yet, or a bad source**: the dry run says it would not save and still returns the figure
   with `derived` — Task 3.
2. **A YAML file that does not parse** (a tab, an unclosed quote): the dry run answers its CS1023 with a field, never a
   500 — Task 3.
3. **Typing fast in the composer**: one request in flight, the last copy wins, and an answer for an older copy never
   overwrites a newer one's — Task 5.
4. **A dry run of an AI figure proposal**: checked, not consumed; the real save still consumes it — Task 3.
5. **A stale draft while typing** (someone else saved): the dry run is 409 CA0203 and the composer offers Reload, as a
   save does — Task 5.

---

### Task 1: a figure kit is one class

**Files:** create `packages/code-figures/src/code_figures/kit.py`; modify the nine kit modules, `registry.py`,
`__init__.py`; `code_schema/edits.py` (`AddFigure`'s component lookup), `apps/api/.../studio/ai_context.py`; tests in
`tests/figures/` that name `COMPONENTS`.

**Produces:** `FigureKit(ABC)` with `KITS: ClassVar[dict[str, FigureKit]]`, class attributes `name`, `codes`,
`starter`, `tasks` (default `{}`), `schema` (a cached property reading `schemas/<name>.json`), methods `check(data) ->
list[Finding]` (default `[]`), `derive(data) -> dict[str, object]` (default `{}`). Registration in `__init_subclass__`
by instantiating once. `registry.py`: `figure_findings`, `derived` over `FigureKit.KITS`; `CODES` = shared codes ∪ each
kit's `codes`. `COMPONENTS` is gone; callers use `FigureKit.KITS`.

- [ ] Test first, `tests/figures/test_kits.py`: every name in `FigureKit.KITS` has its schema file; every kit's
  starter has no findings and derives; `CODES` equals the old set (written in the test once, from today's registry);
  `FigureKit.KITS` has the nine names. Run → fails (no module).
- [ ] Implement; move each module's `check` and `derive` into its class as methods (helpers stay module functions).
- [ ] Run `uv run pytest tests/figures tests/schema apps/api/tests -k "figure or composer or kit" -q && uv run mypy`.
- [ ] Commit `refactor(figures): a figure kit is one class`.

### Task 2: a problem kit is one class

**Files:** `packages/code-problems/src/code_problems/kit.py`, `count_kmers.py`, `de_bruijn_edges.py`, `registry.py`,
`questions/kit.py` and its kits, `__init__.py`; callers keep `KITS[name].generate(...)`.

**Produces:** `Kit(ABC)` with `KITS` registry, class attributes `name`, `rung`, `schema`, `max_bytes`, `about`, `says`,
`example`, `mistakes: ClassVar[Mapping[str, Callable[[Case], str]]]`, and methods `rules`, `cost`, `generate`, `solve`,
`check`. `QuestionKit(ABC)` the same way for `questions/`. `registry.KITS` and `QUESTION_KITS` read the registries.

- [ ] Test first: every registered kit passes its 20-seed self-test (existing test, over the registry) and has every
  member; `KITS` and `QUESTION_KITS` hold today's names. Run → fails on the new names.
- [ ] Implement by moving each module's functions into its class.
- [ ] Run `uv run pytest tests/problems tests/schema apps/api/tests -k "problem or variant or kit" -q && uv run mypy`.
- [ ] Commit `refactor(problems): a problem kit is one class`.

### Task 3: the server checks

**Files:** `code_schema/figures.py` (problems carry `field`; `drawable(stem, text) -> FigureFile | None`, the figure as
read when only alt, source or unknown keys are wrong); `apps/api/.../studio/drafts.py` (`check`); `api.py` (`EditIn.
dry_run`, `CheckedOut`, `GET /figure-kits`); `ai_drafting.save_figure` (dry run consumes nothing); schemas.

**Produces:**
- `drafts.check(draft, *, based_on, edit, images=None) -> Checked(saves: bool, problems, warnings, node: Node | None)`,
  the save's path with no revision, under the same lock and stale check.
- `CheckedOut { saves: bool, problems: list[ProblemOut], warnings: list[ProblemOut], figure: StudioFigureOut | None,
  problem: ProblemShownOut | None }`; `POST …/edits` answers it when `dry_run` (200), else `SavedOut` as now.
  `figure` is the edit's figure from the saved node, or else `drawable(text)` of the edit's text.
- `GET /api/studio/figure-kits` → `list[FigureKitOut { name, schema, starter, derived, tasks: list[{name, schema}] }]`.

- [ ] Tests first, `apps/api/tests/test_dry_run.py`: a good `set-figure` → `saves` true, `figure.derived`, no revision
  made; a figure with no alt → `saves` false, CS1024 with field `alt`, `figure` still drawn; a YAML error → CS1023
  with a field, 200; a stale revision → 409 CA0203; a dry run with an AI proposal leaves it `ready`; `set-problem` →
  `problem` with its sample; `GET /figure-kits` lists nine with starters that read. In
  `tests/schema/test_figures.py`: a data finding is a `Problem` with `field` `data.rows[0][1]`. Run → fails.
- [ ] Implement. Budgets in `test_studio_budgets.py`: a dry run of `set-figure` and of `set-problem` within the save's.
- [ ] Export `openapi.json`; `npm run api-types`. Run the API suite, mypy.
- [ ] Commit `feat(api): a dry run checks an edit as its save would, and figure kits are served`.

### Task 4: the web's types and one record per kit

**Files:** `apps/web/scripts/generate-figure-types.ts` (types and readings only), `figures/schemas.ts` (generated),
create `figures/kits.tsx` (`FIGURE_KITS: Record<Component, FigureKitView>`: `draw`, `says?`), `figures/types.ts`
(`Schema`, `Finding`); `registry.ts` folds into `kits.tsx`; `Figure.tsx` (`drawable` without validating);
`summary.ts`'s words move into each kit's `says`.

- [ ] Test first: `kits.test.ts` — `FIGURE_KITS` has exactly the generated `Component` names; `drawable` of an unknown
  component is false and of a known one true. Run → fails.
- [ ] Implement; `Schema`/`Finding` imports point at `figures/types.ts`.
- [ ] `npm run lint && npm run typecheck && npm test`.
- [ ] Commit `refactor(web): a figure kit is one record`.

### Task 5: the composer asks

**Files:** `studio/composer/useWorkingCopy.ts` (the text stays local; `useDryRun(draftId, edit)` asks), create
`studio/composer/useDryRun.ts`; `ComposerPage.tsx`, `Choose.tsx` (served kits), `SchemaForm.tsx`/`formable.ts`
(served schemas), `Interaction.tsx` (served tasks), `ChecksList.tsx`, `StateStrip.tsx`; `api/queries.ts`
(`useFigureKits`); delete `figures/validate.ts`, `kits.ts`, `read.ts`, `domain/{compareGraphs,graphArtifacts,
kmerGraph,kmerWindow,readTiling}.ts`, `cases.test.ts`, `domain/domain.cases.test.ts`, `schemas.test.ts`.

**Produces:** `useDryRun(draftId: string, edit: Edit | null) -> { checked: CheckedOut | null, pending: boolean,
error: unknown }`: debounced 500 ms, one request in flight, a newer edit replaces a queued one, answers for older
edits dropped. `useWorkingCopy` returns `figure` (the last `checked.figure`), `problems` (from `checked.problems`, as
`Finding`s by `field`), `lastGood`, `asking`, `ready` (`checked.saves` for the current text).

- [ ] Tests first: `useDryRun.test.ts` (fake timers: a burst sends one request after 500 ms; a second burst while one
  is in flight sends once after it lands; an old answer is dropped); `ComposerPage.test.tsx` updated to answer dry
  runs (`POST …/edits` with `dry_run`). Run → fails.
- [ ] Implement; remove the files listed.
- [ ] `npm run lint && npm run typecheck && npm test && npm run build`.
- [ ] Commit `refactor(composer): the composer asks the server, and the browser's figure checks are gone`.

### Task 6: the problem tab asks

**Files:** `studio/problem/ProblemTab.tsx`, `ProblemForm.tsx`, delete `findings.ts` (and its test).

- [ ] Test first: `ProblemTab.test.tsx` — typing sends one `set-problem` dry run after 500 ms; its problems show under
  their fields; Save is offered only when `saves`. Run → fails.
- [ ] Implement with `useDryRun`.
- [ ] Web suite; commit `refactor(problem): the problem tab asks the server`.

### Task 7: the record

- [ ] A guard: no file in `apps/web/src` outside generated ones imports a schema validator or defines a figure check
  (`tests/guards/test_no_browser_checks.py`: `validate(` from figures, `figureFindings`, `derive(`); watched failing on
  `refactor/editing`.
- [ ] Everything CI runs, the stack check included; a journal entry; `CLAUDE.md`'s layout lines.
- [ ] Commit `docs: part 8, kits`.
