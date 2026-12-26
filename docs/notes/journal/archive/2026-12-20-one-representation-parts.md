# The refactor: what it is, and its parts

## Where things stand

- **The audit is done**: [`2026-12-19-code-audit.md`](../research/2026-12-19-code-audit.md), both passes. All
  source was read but migrations and generated files; both suites pass; line coverage of packages and API is 95%.
- **The rules are agreed**:
  [one representation](../../superpowers/specs/2026-12-20-one-representation-design.md) (N1–N8).
- No code has changed yet. Feature work (the walkthrough, #324, M9) waits until part 5 is in, then runs beside.

## The parts

Each is a short spec, a plan, and one reviewed branch. Order matters up to part 6.

| # | Part | Done when |
|---|---|---|
| 1 | **Defects and waste.** The seven defects (#557–#563); review loads a draft once; Studio loads apart from the learner's bundle; prose stops being rebuilt | each defect has a test; approving a block takes under 100 ms and 30 queries, held by a budget test |
| 2 | **Top level and test setup.** The audit's Section 1; one shared fixture for the index and paths; tests where coverage is weakest | the tree is as proposed; no test file builds its own index |
| 3 | **Lists and limits.** One home for each, real unions in the API, a generated file for the web, the one-home guard | the guard passes; `LEVELS` and the rest are gone from the web |
| 4 | **Foundations.** `code-validation`, `code-graph`, `core` with errors as classes | no status is built by hand in a route; one cycle finder |
| 5 | **The node.** Block and answer types, node parts, parsed once; the shared grading cases | a throwaway block type takes one class and one React file |
| 6 | **One document.** The index as JSON, the API sending domain classes, fresh migrations | `snapshot.py`, the row builders and both `block_out` are gone; opening a node is one query |
| 7 | **Editing.** Edits as commands, provenance, `ItemRef` | nothing compares a function's name; no prefix is cut from a string |
| 8 | **Kits.** Figure and problem kits as classes; the composer asks the server | a kit is one Python class and one React record; the TypeScript copies are gone |
| 9 | **Jobs.** One job, then each AI feature on it | one state machine, one "stuck" rule |
| 10 | **Studio split**, one app at a time | no app imports another's internals |
| 11 | **The web.** Shared controls, `RouteGraph`, the older pages on the newer patterns, no folder cycles | one tab bar, one segmented control, one field |

## Decisions made, and why

- **One class per thing, sent as it is.** A prototype showed plain dataclasses serve as domain, JSON, API and
  TypeScript union at once, so the copies buy nothing.
- **The index becomes a document**: no question or resource is ever queried by its own fields.
- **Figure checks leave the browser** (N5), which reverses M6.5. Only Studio's composer ran them.
- **Waste goes first**, before any structure: it is small, and its budgets protect the rest.

## Open questions

- Whether archived plans and journals leave the tree. Proposed; git holds them. Nothing is deleted until the operator says.
- Whether a try question and an exam question become one class. Part 5's spec decides.

## Traps

- The two graders already disagree, so write the shared cases before touching either.
- Coverage is lowest where part 9 and part 10 work hardest (tracks, implementing, skeletons): part 2 fills it first.
