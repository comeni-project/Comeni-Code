# Settings 3: where lessons come from, and what is left to set up

**Status:** approved by the operator on 2026-12-31 in conversation, with parts [1](2026-12-31-settings-1-github-design.md) and [2](2026-12-31-settings-2-people-design.md). **Issue:** #670, of #667.
**Changes:** P5 of self-hosting part 4: which source a site has is read when it is used, not when it starts.

## Decisions

**L1. One group, *Lessons*: written here, or the published ones.** `site.authoring()` reads it. A variable still wins and locks it: `CODE_CONTENT_PACKAGES`
says published; a GitHub App or a content folder in `.env` says written here.

**L2. An installed site starts with the published ones, a checkout with writing.** The installed Compose file says so by `CODE_CONTENT_DEFAULT`, which decides nothing once somebody chose. So it no longer locks the page.

**L3. Published ones are chosen only when there are some:** a kept package, or one at our address. Another address is set in `.env` only: who controls it controls every lesson of the site.

**L4. A change is followed at once,** by the follower that runs anyway. What readers see stays until the new source is read. Drafts, the linked GitHub App and landings under way, queued ones too, are kept while a site shows published lessons, and go on when it writes again.

**L5. What is left to set up is a list on the Settings page,** each step with a link to where it is done, there while a needed one is left. An app names its steps beside its notices, and a step is done when it is so: nothing is stored or ticked.
On an installed site a notice says that some are left. Needed: who runs the site; where lessons land, or lessons to show; backups, on an installed site. Not needed: mail, other people, a model.

## Rejected

- **The address on the page:** a first build had it. Packages are ordered by version alone, so another publisher's could be passed over for ours.
- **A setup wizard:** a second place for each setting, seen once.
- **Asking at the first start:** the site cannot be reached before it has started, and has a good answer already.
- **Dismissing a step:** a needed one that is dismissed is still needed; the others go away with the list.

## Tests

Switching both ways with a stub GitHub; nothing published; each variable that locks; the installed default; each step, done and not.
