# Accounts an Operator Runs: Implementation Plan

**Goal:** an operator adds people, gives them password links and stops them, with mail or without, and every change of
access shows who made it.

**Architecture:** one module, `accounts/people.py`, is the only writer of a role and a state; it raises the counts that kill
links and sessions and writes the event. The link is allauth's own, signed with one more number. The site's facts reach the
web as one object.

**Spec:** [accounts an operator runs](../specs/2026-12-30-self-host-5-accounts-design.md) (A1–A9). Issue #629.
**Execution:** native, one fresh review of the branch at the end.

## Constraints

Links live 3 days, work once. No last sign-in anywhere. Refusals are `DomainError` classes with codes in `diagnostics.yml`.
50 people a page. Commits `fix`/`feat` one logical change each. Boards before screens.

## Review focus

1. A password being set while its account changes: the operator's act stands.
2. A stale tab acting on a removed account, or an operator who has just stopped being one.
3. An address in other capitals, or held by an unverified sign-up, added twice at once.
4. Mail that hangs: the link is shown all the same.
5. A site already running: pending invites and old session cookies after the migration.

## Tasks

### 1. The five defects (#648–#652)
**Files:** `accounts/{adapter,models,api,team}.py`, `learning/evidence.py`; a test of each, on two connections where it is a race.
**Produces:** `AccountAdapter.set_password` (password column only, conditional); `User.sessions_ended`, in
`get_session_auth_hash`; `SocialAccountAdapter` refuses connect; removed accounts are not found; `evidence.store` locks.

### 2. People: the one writer, the link and its record (A1, A2, A8, A9)
**Files:** `accounts/{people,links,models}.py`, a migration, `accounts/api.py`; `invites.py` and its command deleted;
`account.py` (anonymise, export); `tests/guards/apps.py`; `diagnostics.yml`.
**Produces:** `people.add/link/change_role/deactivate/reactivate/remove(…, by)`, `AccessEvent`, `User.link_count`,
`LinkTokens`; `/api/people` (list, add), `/api/people/{id}/{link,role,deactivate,reactivate,remove,history}`,
`/api/people/changes`.

### 3. The site's settings and facts (A3–A6)
**Files:** `config/{env,auth,settings}.py`, `.env.example`, `accounts/{adapter,api}.py`, `ops/`.
**Produces:** `CODE_SIGN_UP`; `MeOut.site`; mail to nowhere; the link at `/set-password#…`.

### 4. The pages (A3, A5, A7)
**Files:** `.design/build_pages.mjs`; `account/{SetPassword,ForgotPassword,SignUpPage,SignInPage,AccountPage}`,
`studio/people/*`; Join, reset and Team pages deleted. A browser walk with no mail, from `createsuperuser` to a finished reset.

### 5. Proof, review, documents
Two connections, 5,000 accounts, the running stack's logs; every suite; a fresh reviewer; `now.md`, `CLAUDE.md`, the archive.
