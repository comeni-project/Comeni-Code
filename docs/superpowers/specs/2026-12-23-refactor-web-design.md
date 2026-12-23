# Part 11 · The web: shared controls, one route graph, no folder cycles

**Status: proposed, 2026-12-23; not yet approved by the operator**, written while the operator was away, who asked that the parts be
followed through ("keep going following the plan"). Part 11 of the
[one-representation refactor](2026-12-20-one-representation-design.md) (N1, N5, N7). Done when **one tab
bar, one segmented control, one field** (the parts list), **one walk of a needs graph** (N5's
`RouteGraph`), and **no import cycle between the web's folders** (the audit's Section 3). Sections are
numbered W. Three fresh reviews read it against the code; the last found no material problem.

The operator's bar for part 10 holds here: one source of truth, no work twice, good abstractions and
interfaces; "architecture quality is the name here".

## W1 · Approaches

- **A, chosen: a `ui/` folder of Code's own controls**, each a component over today's classes, so a
  page looks exactly as it does now. Pages import them; nothing else draws a tab bar, a segmented control
  or a labelled field.
- **B, rejected: a headless component library** (Radix, React Aria). Its primitives are good, but Code
  would use four of them, R1 does not name it, and every control's markup and focus handling would change
  under the screens; the risk buys little at this size.
- **C, rejected: leave each page its copy.** Today eight tab bars, seventeen segmented controls or
  toggle sets and about forty hand-made labelled fields differ in their keyboard handling and their ARIA;
  a fix lands in one and not the others.

## W2 · The controls

`apps/web/src/ui/`, one file per control, each with its test. Every control is controlled (a value and a
callback) and takes a `className` for the layout it sits in, never for its own look.

- **`Tabs`** with **`TabPanel`**: a `tablist` of `tab` buttons, `aria-selected`, each tab's id and its panel's
  derived from one `id` prop so `aria-controls` and `aria-labelledby` are wired. **Manual activation**: arrow
  keys, Home and End move focus; Enter or Space selects, so a tab change that asks first (the workbench's
  save-and-leave guard, `WorkbenchPage.tsx:130`) never fires on an arrow key. A tab's label is a `ReactNode`
  (the drafts' and land's counts). Three looks by `look`, each drawn today: `"page"` (the underline),
  `"panel"` (a side panel's, full width) and `"pill"` (`studio/workbench/ImageAdder.tsx`, which switches
  two panels and so is a tab set). Whether a tab drives the URL or local state is the page's: Tabs
  only reports the choice.
  - **The nine tablists**: `DraftsPage`, `ReviewPage`, `LandPage`, `AIPage`, `WorkbenchPage` (twice),
    `ExamSidePanel`, `ImageAdder` (`"pill"`), and `review/BlockPanel.tsx`'s pill set, which is a choice
    (Segmented below), not tabs.
  - **Not this control**: `route/Tabs.tsx` is navigation (links with `aria-current`) and stays a nav.
- **`Segmented`**: one of a few, from real radio inputs in a `fieldset` (`studio/ai/Segmented.tsx` moves
  here). Keys are a `string`, a `number` or a `boolean` (`Segmented<T extends string | number | boolean>`),
  so an on-off choice and a count are one. An option's label is a `ReactNode`, or a function of whether it
  is chosen (the self-test's count shows "all 12" only when chosen), with an optional accessible `name`.
  Options may be disabled. Two sizes by `size`: `"sm"`, today's majority (`px-[13px] py-[5px]
  text-[12.5px]`), and `"md"` (`px-3.5 py-1.5 text-[13px]`, `node/FirstSteps.tsx`'s); each site moves to the
  nearer size, its change listed (W5).
  - **It replaces** (one of a few): `node/FirstSteps.tsx`, `route/RoutePage.tsx`, `identity/Specimen.tsx`,
    `studio/workbench/ExamSidePanel.tsx` (its look), `studio/workbench/PreviewPanel.tsx` (boolean),
    `studio/composer/ComposerPreview.tsx`, `studio/implementing/ImplementingPage.tsx`,
    `studio/requests/RequestsPage.tsx` (its two `aria-pressed` sets are one seven-option choice),
    `studio/review/BlockPanel.tsx`'s pill set, the hand-made radio copies (`studio/team/RoleSwitch.tsx`,
    `studio/workbench/AnswerEditor.tsx:115`, `selftest/TestStart.tsx`'s question count), and the two that
    use it today (`studio/ai/Models.tsx`, `Usage.tsx`).
  - **Not this control**, each staying as it is: choice cards with a description each
    (`placement/LevelChoice.tsx`, `selftest/TestStart.tsx`'s kinds), an answer's options (`node/TryQuestion.tsx`,
    `node/TestQuestion.tsx`), an item chosen in a list (`start/StartPage.tsx`, `studio/assistant/AssistantPage.tsx`,
    `studio/tracks/TracksPage.tsx`, `studio/composer/Choose.tsx`), and toggles each on or off by itself
    (`explore/ExplorePage.tsx`'s filters, `figures/domain/parts.tsx`'s selection). One named exception: the
    Explore level filter (`explore/ExplorePage.tsx:216`) is one of a few, drawn as chips with a count each;
    it keeps its look, named in the guard.
- **`Field`**: a label, its control, an optional hint and errors, their ids wired (`htmlFor`,
  `aria-describedby`, `aria-invalid`). It grows from `account/Field.tsx`, which already does this. The control
  is a child and reads its id from context (`useFieldId()`), so `TextInput`, `TextArea` and `Select` (a native
  select; options and optgroups are its children) are small, and a custom control (`MarkdownField`,
  `MathField`, `LettersField`, `NumberField`) takes the id the same way instead of making its own. The
  hand-made field components today (`Describe.tsx`'s `TextField`, `SettingsTab.tsx`'s `SettingField`)
  become uses of it; `account/Field`'s callers move to the child form, each listed. (`composer/SchemaForm`'s
  `Field` is a dispatcher over a schema's values with `aria-label`led controls, not a labelled field.) A checkbox's own label is not a field and stays.
- Nothing else is added: a button, a menu or a confirm moves to `ui/` only where two copies exist (W8).

## W3 · One needs graph

N5 allows the route walk twice, once in Python (the weaver) and once in the web, held by cases both
languages run. Today the web walks a needs graph five times, each its own way: the map's layout
(`route/layout.ts`: needs and unlocks, depth as the longest path), placement (`placement/next.ts`: what
needs a stop; what is left below a goal once a stop is known), Explore's rules (`explore/rules.ts`: a goal's
topics down their needs, stopping at what is held), Explore's page (`explore/ExplorePage.tsx:178`: needs and
leads-to by filtering every topic), and a stop's standing (`route/states.ts:10`: what is needed by
something left).

- **`graph/RouteGraph.ts`**, a folder of its own low in the layers (W4), so route, placement and explore
  all import it downward. Built by two factories, `RouteGraph.ofRoute(route)` (a route's stops; it inverts
  `needed_by`) and `RouteGraph.ofTopics(topics)` (the index's topics, their `needs`).
- **Per node, computed once and kept**: `needs(id)` and `neededBy(id)`, in the route's order for `ofRoute`
  and the topics' order for `ofTopics` (the map relies on it), and `depth(id)` (one past the deepest thing it
  needs). **Per question, computed when asked**, defined as the weaver's walk back (`weave.py:51-62`):
  `below(ids, held = ∅)` is the ids themselves and everything they need, transitively, never walking into a
  held id, and an asked id is never held; `above(ids)` is the ids and everything that needs them. No
  `ordered()`: the server sends a route's stops in order, and the web never orders them.
- **Its five users**, each exactly: the map's layout keeps the graph on its `Layout` (its `needs` and
  `unlocks` maps go; `route/StopPanel.tsx` asks the graph); placement's `left(route, gone)` is
  `ofRoute(route).below(goals, {gone})` and what needs a stop is `above`; Explore's walk is
  `ofTopics(topics).below(goals, held)`, and its standing composes it as the weaver does with forgotten
  topics (`back = goals ∪ (forgotten ∩ whole)`, `held = known − back`); Explore's page asks `needs` and
  `neededBy` per topic; a stop's standing (`route/states.ts:10`) is `needs(id).every(known)`. Their own
  copies go.
- **`tests/fixtures/needs-cases.json`**: topics with their region, level, needs and reasons, the region and level order
  lists the weaver's `Graph` requires, goals, known and forgotten ids, and the answers. The web's test runs
  each case on `RouteGraph.ofTopics` and on Explore's standing. A Python test builds the weaver's `Graph`
  from the same case and runs its public `weave(graph, goals, known, forgotten)`: its stops, as a set, equal
  the web's `below(back, held)`, and for each stop the nodes of its `needed_by` equal
  `ofTopics(case).neededBy(stop) ∩ stops`. So the walk and the forgotten rule cannot drift between the
  languages (N5). `depth` and `above` are the web's alone (the map and placement); their cases are its own.
  A cycle is refused by both.

## W4 · No folder cycles

The web's folders import one another in cycles: counted by pairs, sixteen between subfolders and more with
the roots (`App.tsx` imports every page and the pages import `url.ts` and `levels.ts`; `StudioRoutes.tsx`
imports every Studio page and the pages import `studio/refs.ts` and `studio/SavedViews.tsx`). Counted
honestly, two large strongly connected sets: `account, api, exam, figures, layout, learner, node, placement,
route, selftest, start`, and most of `studio/`.

- **The layers are written once**, as a list in `apps/web/src/folders.test.ts`: each folder (the top-level
  ones and `studio/`'s), lowest first. A folder imports only folders below it. `main.tsx`, `App.tsx` and
  `studio/StudioRoutes.tsx` are the only tops: they import pages, and only a top imports a top (`main` →
  `App` → `StudioRoutes`).
- **The guard** builds the import graph between folders, fails on any import upward and on any cycle
  (strongly connected components, not pairs), naming it, and is watched failing on today's tree.
- **What moves down**: the roots' shared files (`url.ts`, `levels.ts` into a low folder; `studio/refs.ts`,
  `studio/SavedViews.tsx` into `studio/shared/`); **`studio/editing/`** takes what the Studio pages share
  for editing (`edits.ts`, `useDraftEdit`, `bench`, `RefusalNotice`, `MarkdownField` with
  `workbench/markdown`, `tabHold`, `useLeaveWarning`, `composer/open.ts`, `composer/TypedInput`,
  `problem/ParamsForm`); and one move per remaining cycle, each listed in the plan, among them
  `layout/AccountButton`'s use of `account/next`, `api/evidence` against `learner/log` and `sync`, `figures`
  against `node`'s prose and grading, `exam` against `node/TestQuestion`, `learner/useEvidence` against
  `selftest/sitting`, `start/format`, `RouteMap`, `route/NoGoal` (down to `layout`, for placement and the
  self-test) and `route/ConnectingWords` (down below `node`, which shows it). A page
  may use another page's component (review shows a drawn question) when the layers allow it; where they
  do not, the component moves down.

## W5 · What does not change, and what does

- **What a page shows**: controls keep today's classes, text and order. Screens are compared with the
  published canvas in a browser at their real width, at 1440 in light and in dark, before and after
  (CLAUDE.md). The changes a person may notice are listed in the journal, and are these only: a segmented
  control's padding moving to its nearer size (a pixel or two; `studio/ai/Models.tsx` and `Usage.tsx` from
  13 to 12.5px type), and `review/BlockPanel.tsx`'s pill set taking
  the segmented look (its type 12.5 → 13px, its corner 10 → the control's); a segmented control being one tab stop, its
  options chosen with arrow keys (radio inputs, as `Segmented` is today); tabs moved between with arrow keys
  and chosen with Enter. Anything else visible is a finding.
- **The API, the server and the content format.** This part touches `apps/web` and one Python test.
- `api/queries.ts` stays every query key's one home (CLAUDE.md).

## W6 · Guards and measures

- **One of each control** (`ui.test.ts`, by source, over `apps/web/src` outside `ui/`, fixtures and tests):
  no `role="tab"` or `role="tablist"`; no `aria-pressed`, `role="radiogroup"` or `type="radio"` but in the
  files W2 names as not this control (answers, choice cards, lists; `VerdictPanel`, `Interaction` and
  `DraftAI`'s resolve where they are radios of their own kind, each named); no `<label>` that wraps or names
  an `input` (but a checkbox's or a radio's), `textarea` or `select`. Its exceptions are named in it, each with why, and it is watched failing first.
- **One walk**: no file but `graph/RouteGraph.ts` fills a `Map` or a `Set` from `needs` or `needed_by`, or
  keeps a walk's stack over them. Reading a stop's or a topic's needs to draw them is not a walk; the
  readers are named (`node/RouteStrip.tsx`, `route/UpNext.tsx`, `route/StopPanel.tsx`, `node/NodePage.tsx`,
  `studio/skeletons/SkeletonsPage.tsx`, `studio/requests/ProposalDetails.tsx`, `studio/review/BlockPanel.tsx`,
  `studio/land/ReadyTable.tsx`). Fixtures are not read.
- **No folder cycle**: W4's test.
- **Behaviour**: every page test passes, but for queries that now find a control by its role where they
  found it by its tag, and keyboard tests where a segmented control's options moved to arrow keys; each
  such change is listed.

## W7 · Order of work

The layers and their guard (failing); `ui/` with its tests; the tab bars; the segmented controls; the fields,
page by page; `RouteGraph` with its cases in both languages, then its five users; `studio/editing/` and the other folder moves; the guards;
the screens compared; the journal.

*Estimate*: two to three sessions; past double, stop and say so.

## W8 · Builder's calls

- The order of the layers, so long as no folder imports upward and each move is listed.
- Which control, if any, besides the three moves to `ui/` because two copies exist.
- `RouteGraph`'s internal shape, so long as each per-node fact is computed once per graph.
