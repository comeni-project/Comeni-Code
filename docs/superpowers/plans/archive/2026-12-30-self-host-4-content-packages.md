# Content packages: implementation plan

> **For agentic workers:** use superpowers:executing-plans, task by task. Test first; watch each test fail.

**Goal:** a site with no GitHub App shows published versions of the content, and offers no writing.

**Architecture:** `code-schema` writes and reads a package, one `tar.gz`. `PackageSource` is a third source of the follower: it asks an address once a day, keeps packages in Postgres, and
gives the newest this code can read. One fact, `authoring`, decides what Studio, the API and the learner's pages offer.

**Spec:** [content packages](../../specs/archive/2026-12-30-self-host-4-content-packages-design.md) (P1–P10). Issue #628. **Execution:** native.

## Global constraints

- The file is `comeni-code-content.tar.gz`; inside, `package.yaml` with `version` (a whole number from 1) and `commit` (40 hex characters). Limits: 200 MB, 500 MB unpacked.
- `CODE_CONTENT_PACKAGES` is an `http(s)` address or `files`. With the App or `CODE_CONTENT_ROOT` it is refused at start.
- New codes: CS0711 (not a package), CA0118 (writing is not offered here, 404). `code-schema` imports no web and no Django.
- A test never leaves this computer.

## Review focus

1. An upgrade after which the newest kept package is refused and the old index is unreadable: the same round shows the older one. (Task 2)
2. A download that stops halfway, then is whole at the same address with the same `ETag`: taken the second time. (Task 2)
3. An older database restored: asks again, and gets what it lacks. (Task 2)
4. A site moved from `main` to packages, or back: each shows its own source's content, and drafts are kept. (Tasks 2, 3)
5. An author, a reviewer and a signed-out visitor on a learners' site: none meets a blank page. (Task 4)

### Task 1: The package (P1)

**Files:** `code_schema/packages.py` (new), `cli.py`, `diagnostics.yml`; `tests/guards/{purity,test_schema_layers}.py`; `tests/schema/test_packages.py`.

**Produces:** `Package(version, commit)`; `write_package(root, package) -> bytes`; `read_package(data, into) -> (Package | None, problems)`; `unpack(archive, into, limit=)`, which raises `BadArchive`;
`code-schema package ROOT --version N --commit SHA --output FILE`.

### Task 2: Following packages (P5–P8)

**Files:** `config/env.py`, `settings.py`; `content/models.py` (`ContentPackage`, `IndexBuild.version`), a migration; `landing/{_follow,_packages,_github}.py`, `apps.py`; `rebuild_index`; `apps/api/tests/test_packages.py`.

**Produces:** `PackageSource(address)`; `keep(data, etag=, address=) -> ContentPackage | None`; `rebuild_index --package FILE`.

### Task 3: What the API offers (P9)

**Files:** `errors.py`, `api.py`, every `apps.py` with routes, `ai/sites.py`, `ai/_settings.py`, `accounts/api.py`; `apps/api/tests/test_authoring.py`; `openapi.json`.

**Produces:** `routes` entries `(prefix, router, writing)`; `MeOut.authoring`; `Site.writing`.

### Task 4: What the pages offer (P9)

**Files:** `studio/{pages,StudioHome,StudioShell,Rail}`, `layout/AccountMenu`, `studio/team/*`, `start/StartPage`, `route/RoutePage`, `requests/RequestPage`, `account/JoinPage`; a browser walk on both kinds of site.

### Task 5: Publishing (P2–P4), proof and review

The workflow and README of `comeni-code-packages`, kept in `ops/packages/` until that repository exists; the rehearsal in a public throwaway repository; every suite; a fresh reviewer; the journal, `now.md`,
`CLAUDE.md`, the pointers in older specs; pull requests.
