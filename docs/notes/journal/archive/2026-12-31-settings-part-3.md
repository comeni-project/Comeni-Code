# 2026-12-31: settings part 3, where lessons come from, and what is left to set up

Part 3 of #667 (#670), spec L1–L5. No plan document, as in parts 1 and 2.

## What was built

- **An operator chooses whether lessons are written here or published ones are shown.** `site.authoring()` reads it at each use. An installed site starts with the published ones (`CODE_CONTENT_DEFAULT`), a checkout with writing.
- Published lessons are chosen only when there are some, and a change is followed at once.
- **`steps.py`**: an app names what it adds to setting a site up, beside its notices. The Settings page lists what is left; an installed site also says so in a notice.

## What was learnt

- **A default given through the environment looks like a decision.** The installed Compose file set the packages' address for everybody, and so would have locked the page for everybody. A default needs a variable of its own.
- **A setting that is easy to offer can rest on something that was never meant to vary.** The address was on the page in the first build. Kept packages are ordered by version alone, so another publisher's could be passed over for ours; the review found it, and the address went back to `.env`.

## Left

- The operator's own walk on localhost, with real GitHub, is the first real try of all three parts.
