# 2026-12-21 · The refactor, part 7: editing

Branch `refactor/editing`. [Spec](../../superpowers/specs/2026-12-21-refactor-editing-design.md),
[plan](../../superpowers/plans/2026-12-21-refactor-editing.md).

## Done

- **An item is an `ItemRef`** (`code_schema/refs.py`): a kind is a class that reads, writes and finds
  its item. The written form is unchanged, so verdicts, scores and `provenance.json` keep theirs.
- **Provenance is typed**: `Provenance`, `Receipt`, `Binding`, `Source`. The file is written as before;
  the API sends the class, so the web's `Origin` lost its `unknown` cast. An edit takes a node's items
  once (a budget test); part 6 had already removed the 318 body parses the audit found.
- **An edit is a command**: 18 classes in `code_schema/edits.py`, each with `apply`, `describe` (its
  change line) and, where it moves blocks, `relabel`. `Edit.run` is the one path, so every kind carries
  AI origins by construction. `remap`'s branches on a function's name, `Node.origin_mapped` and
  `require_mapping` are gone. `Accepted` keeps an AI proposal's receipt with its edit.
- **One endpoint** (operator, 2026-12-21): `POST /api/studio/drafts/{id}/edits` with `{revision, edit,
  proposal?}`, the edit read by its kind as the class itself. `edit_inputs.py` and about 20 routes went.
  An upload sends its edit as JSON beside the file (an add-image, or a set-image-record for a new
  file); Commons keeps its route. A save drops a file no record names. New codes CA0228, CA0229.
- **Skeleton targets and score keys** are classes (`studio/targets.py`). The request queue needed none:
  its API takes a merge target as two fields.
- **The web** sends the generated `Edit` union; `follow()` reads an edit's kind. `studio/refs.ts` reads
  refs, score keys and merge targets; both languages run `tests/fixtures/item-refs.json` and
  `targets.json`. `ITEM_REFS` is generated from `ItemRef.KINDS`.
- **The guard** `tests/guards/test_cut_keys.py` finds a key cut or built outside its module, or
  `__name__` compared or passed; watched failing on the tree before this part (40 lines).

## Decisions made, and why

- **Drafting is a table keyed by ref class** in `ai_edits.py`, not methods on `ItemRef`: `refs.py`
  cannot import the edits (blocks → refs → edits → blocks).
- **`Accepted` overrides `run`**; no kind a client sends does. Its edit already carried the origins.
- **Two AI figure refusals became CA0205**, raised inside the edit; no client reads CA0507 for them.
- **Tests that save an ad hoc change** use a test-only `Changed` edit (`apps/api/tests/changed.py`).

## Left for later parts

- The review question's flat shape and `TryQuestion.tsx`'s branches: part 11.
- `Key.key` in review stays the written string: 60 comparisons with stored verdicts.

Next: part 8, kits.
