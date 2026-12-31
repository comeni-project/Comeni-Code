# Self-hosting part 7: install, the plan

**Spec:** [the install design](../../specs/archive/2026-12-31-self-host-7-install-design.md). Built natively, test-first, one commit a task.

- [x] **1. `prepare`** (I4, I5): `code_api/config/prepare.py`, `env.load()`; `apps/api/tests/test_prepare.py` kills it after each secret.
- [x] **2. First lessons** (I6): `manage.py first_content`, the *content* health check; `apps/api/tests/test_packages.py`.
- [x] **3. Notices** (I8): `code_api/notices.py`, one function an app, `health/releases.py`, `ContentPackage.asked_at`; the board, Studio's strip
  and the account menu's mark.
- [x] **4. The site** (I1 to I3, I7, I10, I12): `ops/site/` (`compose.yaml`, `env.example`, `README.md`, `pack.py`, `check.sh`, `walk.py`);
  `tests/repo/test_compose.py` compares it with the development stack.
- [x] **5. Privacy** (I9): `CODE_RUN_BY`, `/privacy`, the data sheet.
- [x] **6. The release** (I11): the *install* job; the archive beside `release.yaml`.
- [x] **7. Close:** every suite, `ops/site/check.sh`, `ops/address/check.sh`, a fresh review, the documents, the pull request.
