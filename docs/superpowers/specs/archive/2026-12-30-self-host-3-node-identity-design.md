# Self-hosting, part 3: node identity

Part 3 of nine (#627, under #624). It closes gaps 46 and 63 in [the research](../../../notes/research/2026-12-30-self-hosting.md). **Approved by the operator, 2026-12-30.**

## Why

A node's id is its folder's name. Learners' answers, tracks, requests, drafts and every link store that id. Rename the folder and the node is a new one to all of them: what people knew is
forgotten, its page is a 404, and an open draft of it is dropped at landing. No node has landed yet, so this is the cheapest moment to settle it.

## Done when

- A node renamed, and moved to another folder, keeps its address, its learners' answers, and its tracks and requests, with no row changed in the database.
- A draft open during the rename lands in the new folder. A draft whose node's content changed on `main` is still left out.
- The content repository's check refuses a pull request where an id disappears, a name is used by a second node, a name is taken off the list, or a node's folder holds a file nothing reads.
- Every node has a digest that changes when one of its files does, and not when its folder is renamed or moved.

**Non-goals:** a rename or a removal in Studio (a person does it in a pull request, and both are rare); joining two nodes into one; giving a question a history of its own; packages (part 4).

## Decisions

**I1. The id is the first name the node ever had.** It never changes. A node that was never renamed, which is nearly all of them, is as today: its folder's name is its id. Links in `node.yaml`,
everything the database stores and every address we write use the id. So a rename touches the folder and one line, and no link in any other node.

**I2. One file, `names.yaml`, beside `regions.yaml`**, holds only what was renamed or removed. With neither, there is no file.

```yaml
renamed:
  k-mers: [kmer-basics]        # the id, then every later name; the last is its folder today
removed:
  - old-topic                  # an id; its names stay taken
```

The sketch in the parts list wrote `old-topic: removed`. Two lists are better: `removed` could be a node's name, and a node can be both renamed and later removed.

**I3. What one folder of content must hold to** (`code-schema validate`, so CI and the app alike):
- the last name of a renamed node is a folder that exists, unless the node is removed;
- a name belongs to one node, removed ones included, so no new node takes an old name;
- a removed id has no folder;
- a link names an id. One that uses a later name is refused with the id to write instead;
- **a node's folder holds only files that are read**: the five at its top, `figures/` and `images/`. Today a stray `notes.txt` passes unseen. The unused `data/` folder of M1 goes. Hidden files are skipped, as everywhere.

**I4. What a pull request must hold to**, compared with what it changes: `code-schema validate . --since <the content before>`.
- every id that was there is still there: as a node, or under `removed`;
- a node's list of names only grows.

CI puts both versions in two folders; the package still runs no git. **An id may leave `removed`** only by its node coming back, so a mistaken removal can be undone, and its learners' answers count again.

**I5. A node's digest** is a SHA-256 of its files: each one's path inside the folder, its size and its bytes. `NodeFiles` works it out, in one place. The index keeps it beside each node, and the digest
of a whole build is made from the registries, the folders and these.

**I6. A draft keeps the digest of the node it began from**, instead of the digest of the whole build. **Its folder is where the index says its node is now.** The folder it was opened in is kept only for a node the index does not have: a new one, or one since removed.
- Landing first brings the index to `main`'s head, then compares digests: the same means nobody changed the node, wherever it now is. The comparison no longer asks GitHub about folders.
- If the index cannot reach the head, because `main` is broken, the landing is refused with that sentence and the drafts stay approved.
- A node removed since is left out, and says so. A new node whose name was taken since is left out, as today (CA0307).
- CA0308, *the draft's starting index records no commit*, can no longer happen, and is retired.

**I7. An address works by any name the node has had.** `/node/kmer-basics` answers with the node `k-mers`, and the page puts the id in the address. Search matches the title, the claim and the folder's current name, not an old
one, since a rename usually says the old word was wrong. Nothing else reads meaning in an id. A removed node's page says it was removed, instead of *may have been removed or renamed*.

## What changes where

| Where | What |
|---|---|
| `code-schema` | `names.py` (the file, read and checked), `NodeFiles.digest`, the stray-file rule, `--since`; `read_content` gives each folder its id |
| `code-weaver` | search takes a topic's name apart from its id |
| `content` app | a `digest` on each node; a table of every name and its id, written by the rebuild |
| `drafts`, `landing` | I6; a migration gives a live draft its node's digest, worked out from its first revision, and renames `folder` to `opened_in` |
| web | the node page follows the answer's id |
| `comeni-code-content` | a pull request: its checker moved to the new version, and given the content before the change |

## How it is proved

- **Validator tests**, one per rule of I3 and I4: a rename, a second rename, a rename back to an earlier name, a move alone, a removal, a removal undone, two nodes swapping names.
- **A rename on the real route**, on the Salmon fixtures: answer, open a draft, save a track and a request, rename and move the folder, rebuild; then the page, the answers, the track, the request and the landed files.
- **Landing tests**: the node renamed; changed; renamed and changed; removed; `main` ahead of the index; `main` broken.
- **The content repository's own check**, run by hand on a copy before its pull request, on one good rename and each refused case.

**Tried already:** a landing opened before a rename and merged after it. Git carries the edit into the renamed folder. If the draft added a file, git stops with a conflict, which the pull request shows; nothing is lost.

## Rejected

- **An id that means nothing** (`01J9X4ZK`). Refused in M1 and again now: links in a diff could not be read. A new kind of id could still be given to new nodes later, since nothing reads meaning in one.
- **An `id:` line inside a renamed node's own file.** Nothing in one file can say that a name is taken by a node that is gone, so a shared list is needed anyway; two places would then have to agree.
- **Rewriting what is stored at each rename.** Answers live in browsers too, and in installs we cannot reach.
- **Asking the git history.** A squashed merge or a copied folder loses it, and a package (part 4) carries none.
- **Git's own hash of a folder as the digest.** It saves a function, but ties a node's version to GitHub, and packages have no git.
- **Letting an old name be used again.** Two nodes would answer to one address, and an old link would open the wrong one.

## Risks

- **An old name stays visible** in links between nodes, in addresses and in exports. That is the price of never rewriting anything.
- **An id removed and brought back with different content** gives the new node the old one's answers. No check can know; the reviewer sees the line leave `removed`.
- **Two pull requests, each fine alone, can break `main` together**, since the content repository does not make one wait for the other. As today, `main`'s check fails, the app keeps its last good content, and landings wait (I6).

## What this changes in older decisions

M1P1.2 has *the folder name is the id* and a rename as *a folder move and rewritten links*. The first is now true until a rename; the second is a folder move and one line. M4W.2's *base version* is a node's digest, not a build's. M4L.3 compares digests, not git trees.
