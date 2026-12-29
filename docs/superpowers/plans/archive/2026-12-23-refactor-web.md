# Part 11 · The web — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** one tab bar, one segmented control, one field (`apps/web/src/ui/`); one needs graph
(`graph/RouteGraph.ts`) checked against the weaver; no import cycle between the web's folders.

**Architecture:** controls first, each with its own test, then the pages move onto them one kind at a time; the
graph with its cases in both languages, then its five users; then the folder moves along one layer list;
each guard is written, watched failing on the tree before, and kept.

**Tech Stack:** React 19, TypeScript 7, vitest + Testing Library, Biome; Python pytest for the cross-check.

**Spec:** `docs/superpowers/specs/2026-12-23-refactor-web-design.md` (W1–W8).

## Global Constraints

- What a page shows does not change but for W5's list (segmented padding; `Models`/`Usage` 13 → 12.5px;
  `BlockPanel`'s pill set; arrow keys in segmented controls and tabs). Classes are copied, not restyled.
- Node 24: `export PATH=$HOME/.local/node24/bin:$PATH`; in `apps/web`: `npm run lint`, `npm run typecheck`,
  `npm test`, `npm run build` all pass at every commit.
- `api/queries.ts` stays every query key's home. No new dependency.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. The workbench's tab change still asks before leaving unsaved work, and an arrow key alone never asks.
2. A segmented control with a disabled option skips it with the arrow keys and cannot be chosen.
3. Explore's standing with a forgotten topic equals the weaver's stops for the same case.
4. A field's error is announced (`aria-describedby`, `aria-invalid`) for a custom control (`MarkdownField`).
5. Every page test passes; any query changed from a tag to a role is listed in the journal.

---

### Task 1: The controls

**Files:** create `apps/web/src/ui/{Tabs,Segmented,Field}.tsx` and their `*.test.tsx`; move
`studio/ai/Segmented.tsx` into `ui/`.

**Interfaces:**
- `Tabs<T extends string>({ id, label, look: "page" | "panel" | "pill", tabs: { key: T; label: ReactNode }[], value: T, onSelect: (key: T) => void, className? })`; `TabPanel({ tabsId, tab, children })`.
- `Segmented<T extends string | number | boolean>({ label, options: { key: T; label: ReactNode | ((chosen: boolean) => ReactNode); name?: string }[], value, onChange, disabled?, size?: "sm" | "md", className? })`.
- `Field({ label, hint?, errors?, className?, children })`, `useFieldId(): { id; describedBy; invalid }`, `TextInput`, `TextArea`, `Select` (children are its options).

- [ ] **Step 1: Write the tests**: `tabs_move_focus_with_arrows_and_select_with_enter` (arrow → focus moves,
  `onSelect` not called; Enter → called), `tabs_wire_aria_controls_to_their_panel`; `segmented_is_one_tab_stop_and_arrows_choose`,
  `segmented_skips_a_disabled_option`, `segmented_takes_boolean_and_number_keys`, `segmented_label_may_depend_on_chosen`;
  `field_wires_label_hint_and_errors` (`aria-describedby` lists hint and error ids, `aria-invalid`),
  `a_custom_control_reads_its_id_from_the_field`.
- [ ] **Step 2: Run** `npx vitest run src/ui`. Expected: fails (no module).
- [ ] **Step 3: Build** the three, classes from today's sites (Tabs `page` from `DraftsPage.tsx:38-51`,
  `panel` from `WorkbenchPage.tsx:179`, `pill` from `ImageAdder.tsx:94`; Segmented `sm`/`md` per W2; Field from
  `account/Field.tsx`).
- [ ] **Step 4: Run** the tests, lint, typecheck. Commit `feat(web): ui — one tab bar, one segmented control, one field`.

### Task 2: The tab bars

Move the nine tablists onto `Tabs` (`DraftsPage`, `ReviewPage`, `LandPage`, `AIPage`, `WorkbenchPage` twice,
`ExamSidePanel`, `ImageAdder` as `pill`). The workbench passes its `ask(() => after(...))` as `onSelect`.
- [ ] **Step 1:** add `an_arrow_key_on_the_workbench_tabs_never_asks_to_leave` (Review Focus 1) to the
  workbench's tests; run; expected: fails or passes trivially today, recorded.
- [ ] **Step 2:** move each page; run its tests; list every query changed. Commit `refactor(web): the tab bars are one Tabs`.

### Task 3: The segmented controls

Move every W2 "it replaces" site onto `Segmented`; the RequestsPage pair becomes one seven-option control;
`TestStart`'s count uses a number key and a chosen-label. Each site's size per W2; list each pixel change.
- [ ] Per site: its test passes, keyboard tests updated to arrows (listed). Commit `refactor(web): one segmented control`.

### Task 4: The fields

Move `account/Field`'s callers to the child form; `Describe`'s `TextField`, `SettingField`, and every hand-made
labelled text field (a `<label>` wrapping or naming an input, textarea or select) onto `Field`; `MarkdownField`,
`MathField`, `LettersField`, `NumberField` read `useFieldId()`.
- [ ] Add `a_markdown_fields_error_is_announced` (Review Focus 4). Commit per area (account, studio, learner).

### Task 5: The needs graph and its cases

**Files:** create `apps/web/src/graph/RouteGraph.ts` (+ test), `tests/fixtures/needs-cases.json`,
`tests/weaver/test_needs_cases.py`.

**Interfaces:** `RouteGraph.ofRoute(route: RouteOut)`, `RouteGraph.ofTopics(topics: ExploreTopicOut[])`;
`needs(id): string[]`, `neededBy(id): string[]`, `depth(id): number` (each cached); `below(ids: Iterable<string>, held?: ReadonlySet<string>): Set<string>`, `above(ids): Set<string>`; a cycle throws `NeedsCycle`.

- [ ] **Step 1:** the cases (at least: a chain, a diamond, held inside, a held goal ignored, forgotten
  returning a known topic, a cycle), each with topics (region, level, needs with reasons), region and level
  order lists, goals, known, forgotten, and expected stops and needed_by.
- [ ] **Step 2:** the Python test builds `code_weaver.Graph` and runs `weave(graph, goals, known, forgotten)`:
  stops as a set and each stop's `needed_by` nodes equal the case's; the web test runs `ofTopics(...).below(back, held)`
  and `neededBy(s) ∩ stops`. Run both; expected: the web's fails (no module), Python's passes.
- [ ] **Step 3:** build `RouteGraph`; depth and above web-only cases. Commit `feat(web): one needs graph, held to the weaver by shared cases`.

### Task 6: Its five users

`route/layout.ts` (Layout carries the graph; `StopPanel` asks it), `placement/next.ts` (`left` = `below(goals, {gone})`,
`needing` = `above`), `explore/rules.ts` (walk and standing composed as W3), `explore/ExplorePage.tsx:178`
(`needs`/`neededBy`), `route/states.ts:10` (`needs(id).every(known)`).
- [ ] Add `explore_standing_with_forgotten_matches_the_cases` (Review Focus 3). Each user's tests pass. Commit
  `refactor(web): every needs walk is RouteGraph`.

### Task 7: The folders

**Files:** create `apps/web/src/folders.test.ts` (the layer list; SCCs; tops `main.tsx`, `App.tsx`,
`studio/StudioRoutes.tsx`).
- [ ] **Step 1:** write it with the layer order of the spec's third review; run; expected: fails, naming the
  cycles (record them).
- [ ] **Step 2:** the moves of W4 (`url.ts`, `levels.ts`, `format` down; `studio/shared/` for `refs.ts`,
  `SavedViews.tsx`; `studio/editing/` for its list; `NoGoal` to layout; `ConnectingWords` below node; the rest
  per cycle, `sitting`'s types carried down). Run lint, typecheck, tests after each move.
- [ ] **Step 3:** the guard passes. Commit `refactor(web): the folders import downward only`.

### Task 8: The control and walk guards

**Files:** create `apps/web/src/ui.test.ts`.
- [ ] Write the checks of W6 (one of each control; one walk), with their named exceptions; watch each fail on
  the tree of Task 1's commit (record); they pass now. Commit `test(web): one of each control, one walk`.

### Task 9: Screens and docs

- [ ] Compare every changed screen with the published canvas at its real width, 1440 light and dark
  (Firefox headless as the fallback); a change not in W5's list is fixed.
- [ ] Journal entry (`docs/notes/journal/2026-12-23-refactor-part-11.md`) with the visible changes and every
  changed test query; CLAUDE.md's layout line for `apps/web/` (held to 300 lines). Everything CI runs, and
  `ops/stack-check.sh`. Commit `docs: part 11`.
