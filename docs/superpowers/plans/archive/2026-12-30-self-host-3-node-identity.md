# Node identity: implementation plan

> **For agentic workers:** use superpowers:executing-plans, task by task. Test first; watch each test fail.

**Goal:** a node can be renamed or moved and stay the same node to everything that names it.

**Architecture:** `names.yaml` maps each renamed node's id to its later names. `read_content` turns a folder's name into an id through it, so nothing above it knows about names.
Each node has a digest of its files, which the index and a draft keep; a landing first brings the index to `main`'s head and then compares digests.

**Spec:** [node identity](../../specs/archive/2026-12-30-self-host-3-node-identity-design.md) (I1–I7). Issue #627. **Execution:** native.

## Global constraints

- The file is `names.yaml`, with `renamed` (id → list of later names, the last is the folder) and `removed` (ids). Names are slugs. The file is optional.
- New codes: CS0613 (the file's shape), CS0614 (a name of two nodes), CS0615 (no folder of that name), CS0616 (a name taken off the list), CS0707 (a file nothing reads), CS0708 (a folder with a taken name), CS0709 (an id gone). CA0308 is retired, never reused.
- `code-schema` runs no git and stays pure. No row that stores an id is changed.

## Review focus

1. Two nodes swapping names, or a new node given a node's old name: refused, never one node read as the other. (Task 1)
2. A `names.yaml` that does not parse: one problem, and no crash or flood of others. (Task 1)
3. An index built by the version before: read as none and built again, not served with empty digests. (Task 2)
4. A landing while the follower holds its lock, or while `main` moves: it waits, or is refused with the drafts kept. (Task 3)
5. A draft of a renamed node with a problem or image: every file lands in the new folder, none in the old. (Task 3)

### Task 1: The format (I1–I5)

**Files:** `code_schema/{names,history}.py` (new), `content.py`, `node.py`, `files.py`, `cli.py`, `graph.py`, `diagnostics.yml`; `code_weaver/{find,cli}.py`; `tests/schema/test_{names,history}.py`.

**Produces:** `Names(renamed, removed)` with `id_of(folder_name)`, `owners`; `read_names(root) -> (Names, problems)`; `Content.names`, `Content.digests`; `NodeFiles.digest`;
`history_problems(before: Content, after: Content) -> list[Problem]`; `code-schema validate ROOT --since OLD`; `Target.name`.

### Task 2: The index and the pages (I5, I7)

**Files:** `content/{models,index,live,reads,_builds}.py`, `content/api`, a migration; `web/src/node/NodePage.tsx`.

**Produces:** `LiveIndex.digests`, `LiveIndex.names` (every listed name → id), `LiveIndex.id_of(name)`; `NoSuchTopic` says *removed* when it was.

### Task 3: Drafts and landing (I6)

**Files:** `drafts/{models,_reading,_checks,_look,_saving,schemas}.py`, a migration; `landing/{_batch,_follow,_github,api}.py`.

**Produces:** `drafts.folder_of(draft, index)`, `Look.folder`; `Draft.opened_in`; `follow(source, wait=True)`. `GitHub.folder` goes.

### Task 4: Proof

- [ ] The rename walk on the Salmon fixtures; `comeni-code-content`'s check tried on a copy; every suite; a fresh reviewer; the journal; both pull requests.
