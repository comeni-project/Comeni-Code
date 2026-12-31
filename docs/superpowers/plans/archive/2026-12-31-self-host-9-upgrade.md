# Self-hosting part 9: upgrade, the plan

**Spec:** [the upgrade design](../../specs/archive/2026-12-31-self-host-9-upgrade-design.md). Built natively, test-first.

- [x] **1. Whose database** (U1, U2, U5): `code_api/config/volume.py` holds `databases`; the settings loader opens the entry of its own release; `prepare` says what is wrong, and `--look` does so for
  a release that is not installed. `apps/api/tests/test_volume.py` cuts every change after each write.
- [x] **2. The order of names** (U7): Postgres' builtin rule in both Compose files; `code_api/sorting.py`.
- [x] **3. The steps** (U3, U6, U8): `code_api/backups/_upgrade.py`, and the room kept, which a restore uses too; `apps/api/tests/test_upgrade.py`.
- [x] **4. The command** (U3 to U5, U10): `upgrade` in `ops/site/site`.
- [x] **5. The check** (U11, U12): `ops/site/upgrade.sh`, in CI, and in a release from the one before it.
- [x] **6. Close:** every suite, a fresh review, the documents, the pull request.
