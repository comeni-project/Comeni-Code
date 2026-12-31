# Settings 1: the Settings page and Connect GitHub

**Status:** approved by the operator on 2026-12-31 in conversation (the approach, what goes where, the order; no mock-ups, the screens change as they use them).
**Issue:** #668, of #667, of #624. **Changes:** M4L.4 (the App from the environment only) and M5G.3 (a key needs `CODE_SETTINGS_KEY`).

**What it is for.** The operator runs Code on their own computer and sets it up there, in the app: no file to edit, no restart.

## Decisions

**S1. A setting is declared once, by the app that uses it.** A small ground app, `installation`, holds them: an `Option` has a key, a label, a line of help, the variable that locks it and its check. An app names its
options in its `AppConfig` (`options`), as it names its routes and notices, and reads one with `installation.get("site.run_by")`. The page draws the list it is sent and knows no key by name.

**S2. The value is read when it is used:** the variable if it is set, then the kept one, then the default. The API, the worker and beat are separate programs, so nothing is copied into Django's settings at start
and a change needs no restart. One small table, `installation`'s `Kept`, holds a value per key, with who changed it and when.

**S3. A variable wins and is shown locked**, as on the AI page. Existing sites keep working as they are.

**S4. Secrets are sealed by one module,** `code_api/secrets.py`, moved from the AI app. **Without `CODE_SETTINGS_KEY` the key is made from `CODE_SECRET_KEY`** (HKDF), so a page can always keep a secret.
An installed site has a settings key of its own, made by `prepare`. Changing the secret key then means entering the secrets again, which the page says. CA0402 is retired.

**S5. The GitHub App is one row of `landing`:** its id, name, sealed key, repository, and the installation, empty until it was found. `from_settings()` answers the App of `.env`, else the row's if it is
installed. So landing and following `main` use one path, whoever set it.

**S6. One check, however the App came.** `check` asks GitHub, as the App: who am I, am I installed on this repository, may I write contents and pull requests and read checks and statuses, and does `.github/studio-app` on `main`
name me. Each miss is a sentence with the link that mends it. The last is a warning, since only our content repository has that file. What GitHub answers is kept; nothing is asked when the page opens.

**S7. An existing App:** its id and its key file, read in the browser and sent once. A key GitHub refuses is not kept.

**S8. A new App** by GitHub's manifest flow. The page posts a form to GitHub, the person confirms, GitHub sends them back with a code that is traded once, within an hour, for the App and its key. The `state` is kept in the
session and compared. The App is private to the repository's owner, has no webhook and asks only for S6's permissions. Then it has to be installed: the page gives the link, and checks again on return. The
`installation_id` GitHub adds to the address is ignored, as anyone can write one; S6 asks GitHub.

**S9. Removing the link** forgets the key here, at any time: a key that leaked cannot wait. The App itself stays on GitHub, and the page says so. **Each landing keeps the repository it began in**: one that is not connected is
neither read nor recorded, and an operator can close it here. Another repository cannot be linked while a landing holds drafts for the first.

**S12. What works is replaced only by what works.** An App that is not installed yet, or a repository typed wrong, leaves the working one in place; a new App is made only when none works. A new App's key is kept before anything
else is asked, since GitHub gives it once. A check that finds the App gone or its key revoked says so, and it is not used.

**S10. Operators only,** and only where lessons are written. No answer ever holds the key: only that one is kept, and its fingerprint as GitHub shows it, to tell two keys apart.

**S11. The page** is `/studio/settings`: *Lessons and GitHub*, *This site* (who runs it), and *Set in files*, read only: the address, HTTPS, backups, mail and sign-up until part 2, and where each is changed.

## Rejected

- **A page for each area,** as the AI page: each new setting then needs a screen, a route and tests of its own. The AI page stays, being about models and use, and is linked.
- **Writing `.env` from the app:** it would need the right to change its own configuration and restart its containers.
- **A personal access token:** it acts as the person, for as long as they stay, and cannot open a pull request that Studio's name is on.
- **Loading kept settings at start:** each program would need a restart, and until then they would disagree.
- **Copying Labs' settings package:** the two repositories share no code, and its controls are for its own page.

## Not known

GitHub's documentation does not say whether a new App may send the person back to `http://127.0.0.1`. If it may not, S8 works only on a real address, and the page says to use S7.

## Tests

A stub GitHub, as the client's tests have: each of S6's misses; a key that is refused is not kept; no answer holds the key; the variable wins; a landing through a linked App; a state that is not ours; removal while landing. A guard that
every declared option is drawn, and that an option's variable is one `Env` has.
