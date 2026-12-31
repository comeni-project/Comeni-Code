# 2026-12-31: self-hosting part 8, backup and restore

Part 8 of #624 (#632), spec B1–B11. Built natively from its plan, test-first.

## What was built

- **Copies** each hour with restic, encrypted before they leave: to a folder, S3, Azure, B2 or a restic server. The newest is read back each day, and old ones go after 30 days. An operator is told
  when any of it fails, by dates, so a dead worker shows too.
- **A restore fills a new database** beside the live one and brings it to this release. One written file then names it as live, so a failure or a power cut leaves one whole site.
- **What it leaves is closed**: it answers 503, sends nothing and runs no task. `./site open` shows its people, deletes again whoever had deleted their account, and ends every session.
- **`./site`** (`backup`, `restore`, `restore --undo`, `open`) only calls Compose. The image carries restic, and the tools of the Postgres that `compose.yaml` runs.
- **`ops/site/check.sh`** does it for real: a folder taken away, a damaged file, a restore killed half way, an undo, and a new server from the archive and the recovery key.

## What was learnt

- **Only the real run found that `DROP DATABASE` cannot be sent from inside that database**; stand-ins for restic and Postgres' tools never could.
- **A killed restic leaves a lock that stops every later copy**, and it never takes that away unasked. The review found it, and three more ways backups would have stopped for good or been out of reach.
- A planted damage may miss what the newest copy uses. Everything kept is read over 30 days for that reason.
- `Task[Any, Any]` type-checks and fails as the worker loads it.

## Left

- Tried with a folder only; the addresses by reading restic's documents, and a server that refuses deletion.
- After a restore, lessons newer than the copy may come a day late. An address that hangs can hold one of the two worker slots for a while.
