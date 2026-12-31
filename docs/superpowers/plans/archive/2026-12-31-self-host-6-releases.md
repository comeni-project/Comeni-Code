# Self-hosting part 6, releases: plan

> **For agentic workers:** built natively in one session (superpowers:executing-plans), then read by one fresh reviewer.

**Goal:** a person presses a button on a green `main`, and two checked images become a release nobody can change.

**Architecture:** the workflow only calls scripts in `ops/release/`, which a test can run. The number reaches the page in a
header; one component moves an old page on.

**Spec:** [releases](../../specs/archive/2026-12-30-self-host-6-releases-design.md) (L1–L9). Issue #630.

## Global constraints

- A release is `release-N`, N from 1; 0 is development, and is neither sent nor compared.
- The header is `Comeni-Code-Release`. A missing one means unknown, never different.
- No job that runs our build or our tests may hold a token that can publish.
- Actions are pinned by commit. What a person types reaches a script through the environment.
- Nothing is created, changed or published on GitHub before the operator has said yes to that thing.

## Review focus

- A search box that writes to the address as one types must not count as following a link.
- An answer just written to IndexedDB when the page is loaded again must be kept.
- The API down while the scripts are gone: a sentence and a way on, no loop.
- `release-10` after `release-9`; a pushed tag that is no release; a draft left by a stopped run.
- A package whose licence text is present but empty.

## Task 1: the number, said once (L2)

`config/env.py` (`release: int = 0`), `settings.CODE_RELEASE`, `site.py` (`release_header`, a middleware), both Dockerfiles
(`ARG CODE_RELEASE=0`), `apps/web/src/api/release.ts` (`heard(response)`, `outdated(): number | null`), `api/client.ts` (one
`ask` around `fetch`).

- [ ] Tests: a released API sends its number on 200, 401 and 404; development sends none; `outdated` is null for a missing
  header, the same number, or a development build, else the number served.
- [ ] Watch them fail; build; pass; commit.

## Task 2: an open page moves (L7)

`apps/web/src/layout/NewRelease.tsx` (`MoveToNewRelease`, `StudioFailed`), `App.tsx`, `learner/store.ts` (`lasting`).

- [ ] Tests: nothing until a link is followed; then one load; not for a change of search only, nor a replaced address;
  waits for a save, and gives up when it takes long; never with storage in memory or `sessionStorage` refused; once a
  number; Studio's script gone and the release new: one load; the same release: a sentence and *Try again*.
- [ ] Watch them fail; build; pass; commit.

## Task 3: a released migration never changes (L6)

`ops/release/migrations.py` (`changed(before, after) -> list[str]`, and a command that asks GitHub), `.github/workflows/ci.yml`
(a step in `python`), `tests/release/`.

- [ ] Tests: edited, renamed, removed are named; a new file and a new layout pass; the highest number wins, not the
  last by text; a draft and a bare tag are ignored; an API that does not answer fails; none yet passes.
- [ ] Watch them fail; build; pass; commit.

## Task 4: notices (L8)

`ops/release/licences.yml` (accepted, unclear, by hand), `ops/release/notices.py`, both Dockerfiles, `ops/nginx/app.conf`,
the account menu, `ops/stack-check.sh`.

- [ ] Tests: a planted package with no text, with an empty one, and with a refused licence each fail; a by-hand entry
  whose package has gone fails too, so the file cannot rot.
- [ ] Watch them fail; build; both images carry the file and `/licenses.txt` answers; commit.

## Task 5: the button (L1, L3, L4, L5)

`.github/workflows/release.yml`, `ops/release/{next,build,push,publish}.sh`, `docs/internals/releasing.md`, `SECURITY.md`.

- [ ] Tests, over a stand-in `gh`: the number after 9 and 10; a commit whose CI is not green is refused; an id that differs
  is refused; the tag is the run's commit. `shellcheck` in CI.
- [ ] Build both images with number 1 locally, push them to a throwaway local registry, pull and compare.

## Task 6: proof and close

- [ ] A browser, with two builds behind one address, as the spec says.
- [ ] The rehearsal, once the operator has said yes to its repository.
- [ ] All suites; a fresh review; documents; the pull request.
