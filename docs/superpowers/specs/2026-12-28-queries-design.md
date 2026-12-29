# Queries and bytes (the second audit's part 5)

**Status: built 2026-12-28, at the operator's "keep going".** Part 5 of #597. The audit's "Wasted work" section
laid each fix out, so the build went straight from it. This spec was written after the build, to record the
decisions; that is a departure from R5, said here rather than hidden.

## Why

The audit found six places that redo work or move bytes they do not need:
- route tabs that refetch on every topic learned;
- a review page that runs one query per text;
- a draft read whole, every revision of it;
- verdicts written one by one;
- figures derived three times;
- a handful of small repeats.

**Done when** each has a test that fails on the old shape (a request, query, read or call counted) and passes on
the new one.

## Q1 · A tab's progress in the browser

A route tab asks its whole route once (`useRoute(goals, [])`), and works out what is left with
`RouteGraph.route`, the weaver's rule the web already shares through `tests/fixtures/needs-cases.json`. Learning a
topic asks the API nothing.

*Rejected:* a progress field on `/api/routes`. Keyed by known ids, it would refetch as often as today.

## Q2 · The text review page

`review_out` prefetches the bundle's texts, their events and their actors once
(`prefetch_related_objects`). A test holds the page to 15 queries.

## Q3 · `Look` reads the latest revision alone

- `revision` is one query.
- `at(number)` reads one revision, once.
- `contributors` comes from a query of the savers only (`only(...)`, no texts).
- `looks()` reads each draft's latest with `DISTINCT ON`, and every draft's savers in one more query.
- `saves` (the whole history) goes; landing's first revision is `at(1)`.

A test counts revisions read whole: five before, one now.

*Rejected:* `defer("texts")` on the history. It would still read every row, and texts would be fetched one by one
when needed.

## Q4 · Bulk verdicts

The reviewer's review is looked up once, and serves the answers, the writes and the sheet. Verdicts are written
with one delete and one `bulk_create(update_conflicts=True)` on `(review, key)`, and the last of a key given twice
wins. A test holds five verdicts to the cost of one.

## Q5 · A figure derives once (N3)

- `code_figures.checked` returns the findings and the derived values (a task's answer included), deriving once.
- `FigureFile.derived` keeps them (`compare=False`), and the index stores them.
- `figure_answers` and `FigureOut` read the kept values.
- A drawn option's figure derives where it is drawn.
- `AddFigure` reads a pasted figure once, then renames it.

## Q6 · The small repeats

- The learner's log is read once per log array, in a module `WeakMap`, and its answers are `ReadonlySet`s.
- A route's layout is kept per route.
- Explore narrows once per typed words.
- `read_content` takes link lines from the text `read_node_files` read.

## What does not change

Every route's answer, every page's words, every refusal. The index's stored shape changes (a figure keeps its
derived values), so a build of the old format is not read (part 1's `IndexBuild.format`).
