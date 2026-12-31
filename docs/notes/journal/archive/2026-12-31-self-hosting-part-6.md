# 2026-12-31: self-hosting part 6, releases

Part 6 of #624 (#630), spec L1–L9. Built natively from its plan, test-first.

## What was built

- **The Release button** (`.github/workflows/release.yml`, `ops/release/`): one job builds and checks, one pushes those
  files, one pulls them without signing in, compares what they hold and makes the release on the commit that was built.
  A release is a whole number. How to make one is `docs/internals/releasing.md`.
- **The number on every answer** (`Comeni-Code-Release`), and an open page that loads itself again once a link is followed
  after it hears of another: never while something is saved, nor where answers live only in the page, nor twice.
- **A released migration cannot change**: CI compares the code of each with the newest release's.
- **Notices in both images**, and `/licenses.txt`. The web image is now nginx's Debian one, and the API's database driver is
  compiled against Debian's libraries, so nearly nothing is collected by hand.

## What was tried for real

Build, push and pull with a registry on this machine; only GitHub's side was a stand-in. A browser with tabs open on
release 1 while release 2 took its place: each moved once, a typed title was saved, two images that disagree did not loop,
and Studio with the network down says so. `ops/address/check.sh` on the new base.

## What was learnt

- An image's fingerprint in a registry may not exist before it is pushed. What it *holds* (its config's digest) is the same
  before, after and once pulled, so that is what is compared.
- A page knows of a release only after it has asked the API something, and an old Studio may still be in the browser's
  cache. Both are fine: it moves at the next link.
- Our middleware must act on the way out only: around a request, the write guard finds it behind every library's write.

- **The fresh review found ten things, all fixed.** The worst: a migration check that ran only in CI let a release made
  meanwhile be ignored, so the release compares again. A link that arrives by a redirect never moved the page. GitHub's
  refusal of a changed workflow comes when a release is *made*, not when it is published.
- For parts 8 and 9, tried in a throwaway: the image can carry the server's own `pg_dump` and restic, copied from their pinned
  images. A copy of 190 MB beside the live database took under 3 seconds; killed half way, it left nothing in the copy and the
  live one whole. `ALLOW_CONNECTIONS false` keeps old code out, but not a connection already open. **A copy that fills the
  disk can stop the live Postgres**, which cannot start again until there is room: check for room first.

## Left

- The rehearsal in a throwaway public repository, *immutable releases*, public packages and release 1 wait for the operator.
