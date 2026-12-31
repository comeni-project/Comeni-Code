# Self-hosting part 8: backup and restore, the plan

**Spec:** [the backup design](../../specs/archive/2026-12-31-self-host-8-backup-design.md). Built natively, test-first.

- [x] **1. Which database is live, and whether it is closed** (B7.4, B8): `code_api/config/volume.py`, used by `prepare`; `apps/api/tests/test_volume.py` stops it
  after each write. The gates: `site.ClosedGate`, `celery.SiteTask`, `first_content`; the web's `ClosedPage`, board first.
- [x] **2. Copies** (B1 to B6): the app `code_api/backups/`; `manage.py backup`; `apps/api/tests/test_backups.py`, with stand-ins for restic.
- [x] **3. Restore and open** (B7, B9): `manage.py restore`, `manage.py open_site`; what they need of people is in `accounts/restored.py`.
- [x] **4. The site** (B10, B11): the image carries restic and Postgres' tools; the `restore` service, `ops/site/site`, the README; `ops/site/check.sh` does it all for real.
- [x] **5. Close:** every suite, a fresh review, the documents, the pull request.
