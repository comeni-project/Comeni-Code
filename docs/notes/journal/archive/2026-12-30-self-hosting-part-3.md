# 2026-12-30: self-hosting part 3, node identity

Part 3 of #624 (#627), spec I1–I7. Built natively from its plan, test-first.

## What was built

- **An id is a folder's first name and never changes.** `names.yaml`, beside `regions.yaml`, holds what a renamed node
  has been called since, and the ids of removed ones. `code_schema/names.py` reads it, `history.py` compares two
  contents, and `code-schema validate . --since <old>` is what the content repository's check runs: a node that is
  gone without a line there is CS0709, a name taken off or an id used again is refused.
- **A node's digest is its files'** (`NodeFiles.digest`). A file in a node's folder that nothing reads is refused
  (CS0707), or a change could reach a folder and no digest.
- **The index** keeps both, and an index built before them is not read: the first follow builds it again.
- **Drafts** keep their node's digest, and ask the index where its folder is. The migration works out the digest of
  drafts already open from their first revision.
- **Landing** compares digests against the index at `main`'s head, bringing it there first and waiting for a follow
  that is running. No call compares folders on GitHub any more, and CA0308 (no starting commit) is retired.
- **`/node/<any name>`** opens the node, and the page puts the id in the address.

## What was learnt

- The content repository's check needs the content as it was. In a pull request's test merge and in a squash on `main`
  alike it is the checked-out commit's first parent, so one line serves both. Tried on a copy of the Salmon nodes with
  real git: an edit, a rename said and unsaid, a line taken off, a removal.
- A rename on `main` while a landing's pull request is open merges cleanly for edited files (git follows the folder).
  A file the landing adds shows as a conflict, which a person sees.
- `makemigrations` asks whether a field was renamed and waits for ever without a terminal: write the rename by hand and
  pass `--noinput`.

- **The fresh review** found six defects, all fixed. Two changes that each pass can merge into a names.yaml that does
  not read, and the check then refused every mend: it now says nothing was compared (CS0710, a warning). A draft opened
  between the upgrade and the first rebuild was kept as a new node's: refused until the index is built. A removed node's
  draft no longer counts as a node to link to.

## Left

The content repository's workflow has to name a merged commit of this one, so its pull request opens after this merges.
