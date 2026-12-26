# 2026-12-23 · The refactor, part 11: the web

Branch `refactor/web`, stacked on `refactor/apps` (#585). [Spec](../../superpowers/specs/2026-12-23-refactor-web-design.md),
[plan](../../superpowers/plans/2026-12-23-refactor-web.md). The spec was read by three fresh reviews; **the operator
has not approved it**: the operator was away and asked for the plans to be followed through to a pull request.

## Done

- **One of each control, in `ui/`**: `Tabs` (with `TabPanel`; roving focus, arrows, Home and End; three looks: page,
  panel, pill), `Segmented` (radios), `Field` (with `TextInput`, `TextArea`, `Select`, and its parts `FieldScope` and
  `FieldLabel` for a field its page lays out). Every tab bar (8), segmented control (13) and labelled field in the app
  goes through them; `account/FormField` is a preset of `Field`.
- **One needs graph**: `graph/RouteGraph`, built from a route or from the index's topics; per node what it needs,
  what needs it and its depth, and per question `below(ids, held)` and `above(ids)`. The map's layout, placement, up
  next and Explore ask it (Explore through a `Catalogue`, built once per answer). `tests/fixtures/needs-cases.json`
  runs in both languages, against the weaver's `weave()` and the web's walk, cycles refused in both.
- **No folder cycles**: `src/folders.test.ts` holds the layers once, lowest first. What moved: `common/` (url, levels,
  format, next), `body/` (a body's blocks, prose, formulas, grading), the evidence fetcher and a self-test's kept place
  into `learner/`, `NoGoal` into `layout/`, `ConnectingWords` into `node/`, `studio/shared/` (refs, SavedViews) and
  `studio/editing/` (what composer, drafting, problem and workbench share for editing).
- **Guards, each watched failing**: the folders (37 upward imports on the tree before), `ui.test.ts` (22 hand-made
  controls and walks, and the labels of 38 files, on the tree before the tabs moved), and `test_cut_keys` now fails if
  a home it names is not a file.

## Screens

Every changed screen was shot before (part 10's tree) and after, at 1440, light and dark, by a headless Chrome over
DevTools with a local operator's session, and compared by pixel. The canvas needs a claude.ai sign-in a headless
browser does not have, so the comparison is with the screens as they were, not with the canvas. Learner pages, the
account forms and every Studio field are identical. What changed, all on W5's list or the one control's look:

- Page tabs are one look: AI and Workbench tabs are 2px taller and their padding 2px narrower; Land's gap is 7px.
- Requests and Implementing views are a segmented control: the chosen view now shows (before, a row of buttons with
  nothing to say which was on).
- Every segmented control has a 2px gap between its options (Map/List, the test's length, Team's roles, Identity's
  theme, the previews' Desktop/Phone and Dark).

## Changed test queries

- A tab's panel is found as `tabpanel` (was a region named "Preview").
- Segmented options are radios, chosen by `checked` (were buttons with `aria-pressed`, or tabs): Specimen's theme,
  First steps' Read/Watch, the route's Map, the exam side panel's Phone and Dark, the workbench's Phone, Implementing's
  views, and Changes in the block panel, problem key and question changes.
- Workbench tabs move with the arrow keys; a new test holds it.

## Rulings

In the plan's ledger; the ones a reader should know:

- One tab look per kind, and the request and implementing views take the segmented look (above).
- A file chooser drawn as a button stays a label (its click target), and the guard skips `type="file"`.
- `Given`, a learner's answer, has one home in `learner/log`; `Pick` and `Answered` live with the kept sitting.
- Explore's needs and leads-to keep list order, so a learner sees no change.
- TDD lapses: the `ui/` controls and `RouteGraph` were written before their web tests.

## Left for later

- The journal is past five pending entries; compact it once parts 7–11 are merged, so `now.md` does not describe
  unmerged work.
- The second audit, which the operator asked for after part 11.
