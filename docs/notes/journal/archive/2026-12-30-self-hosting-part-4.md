# 2026-12-30: self-hosting part 4, content packages

Part 4 of #624 (#628), spec P1–P10. Built natively from its plan, test-first.

## What was built

- **A package** (`code_schema/packages.py`): one `tar.gz` with the registries, every node, the licence and `package.yaml`
  (its version, a whole number, and its commit). The same content gives the same bytes. `code-schema package` makes one,
  and reads it back before writing it. What is damaged, too large or not a package is CS0711. The GitHub client unpacks
  its tarballs by the same function.
- **Following packages** (`PackageSource`): `CODE_CONTENT_PACKAGES` is an address, asked once a day with the `ETag` it
  gave, or `files` for ones given by hand (`rebuild_index --package`). At most two are kept, in Postgres, so a rebuild
  needs no network. A source now offers what it has, best first, and the first that builds is shown: the fallback for a
  refused head of `main` is the same code, and happens in the same round. A round runs when a worker starts.
- **No writing where lessons are not written** (`authoring.py`): each router an app mounts says whether it is for writing
  (`mounts.py`), and those answer CA0118 before asking who is calling. `/api/me` says `authoring`; Studio there is
  Tracks, AI and Team, and nobody is offered a topic request.
- **The publisher** is a repository of its own, `comeni-project/comeni-code-packages`: a *Run workflow* button, one
  script, immutable releases on.

## What was tried for real

In a public throwaway repository with the same workflow and settings: two versions published at once, one waiting for the
other; the same commit again refused; replacing the file, deleting it, moving the tag and deleting the tag all refused by
GitHub; both installed on a scratch site from their release addresses; that site walked in a browser as an operator, a
reviewer, an author and a stranger.

## What was learnt

- A commit of digits alone reads back from YAML as a number: `package.yaml` puts it in quotes.
- Ninja's `view` decorators run before sign-in is checked, but outside its error handlers, so the refusal is answered
  rather than raised.
- **The fresh review** found one defect that would have hurt a site: a disk error while unpacking counted as a bad
  package, and the package then stayed refused until an upgrade. A disk's error is now raised as itself, and no build is
  made from a package that does not unpack. Also fixed: a link in the content was followed when packing; the job that ran
  the validator held the token that publishes, so there are two jobs now; what could go wrong while asking and end the
  round; `rebuild_index` not saying that the package given was refused.

## Left

- `comeni-code-packages` pins a validator on `main`, so it is made when this merges. Its first version waits for the
  first landing (#324), when it is also checked that Studio's App cannot reach it.
- Deleting a release *and* its tag there would make the next publish pick a number GitHub refuses; its README says to
  delete nothing.
