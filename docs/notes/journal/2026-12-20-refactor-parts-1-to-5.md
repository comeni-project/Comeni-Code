# The refactor: parts 1, 2, 3 and most of 5

## Where things stand

- **Five stacked pull requests**, to merge in this order: part 1 (#565), part 2 (#566), part 3 (#567), blocks
  (#568), answers. Each is the next one's base.
- **Part 4 (foundations) is moved after part 5.** Nothing in part 5 needed it.
- **Left of part 5**: a node's files as `NodePart` and `NodeFiles`.

## What changed

- **Part 1**: the seven defects (#557–#563). Approving a block took 3,021 ms and 527 queries, and takes 67 ms and
  34, held by `test_studio_budgets.py`. Studio is a bundle of its own: a learner's first download is 1,053 KB,
  from 1,447.
- **Part 2**: the top level; one test setup; tracks, implementing and skeletons tested through HTTP.
- **Part 3**: lists and limits have one home, and the web takes them from a generated file. A guard finds copies.
- **Part 5**: `Block` and `Answer` are abstract dataclasses, and a kind is one class. Twelve block converters and
  nine API classes are gone; `grading.py` is methods.

## Decisions made, and why

- **The classes themselves are the interfaces** (operator, 2026-12-20; spec N2), not strategy objects beside data.
- **A block takes two web tables, not one file**: how a page draws it (`node/Body.tsx`) and how Studio edits it
  (`workbench/blockKinds.tsx`), so a learner does not download the editors.
- **The API still sends a question's answer flat.** Part 6 sends the classes, and the web's answer code changes
  then, once. Until then an answer kind is one Python class but still several places in the API and the web.
- **`conftest.py` and `.design/` stay where they are**: the first covers both test trees; the second may be the only
  copy of the boards.

- **No list of kinds is written anywhere.** The classes are the list; the API's types and the web's come from them.
  Tried with a throwaway block: one class, then two lines the compiler asks for.

## What the second look found

- Studio could never save *goes deeper* links (#570): it sent `goes_deeper`, and the API takes `goes-deeper`. The
  web test stubbed the wrong path. **A path or a word written by hand on both sides is where the next one is.**
- The AI page still had a branch for *arrives with M7*.

## Traps

- **A fingerprint now holds a block's and an answer's kind**, so AI receipts in local drafts no longer match. Part 6
  rebuilds the database.
- Compose hands `.env` to the containers: a host path there reaches the image unless `compose.yaml` sets it.

## What is next

1. `NodePart`, then part 4, then part 6, which deletes local drafts and accounts.
2. After part 11, the second audit the operator asked for.
