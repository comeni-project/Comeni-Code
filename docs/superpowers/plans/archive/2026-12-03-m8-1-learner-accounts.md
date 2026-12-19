# M8.1 Learner accounts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Anyone 13+ signs up with a verified address. An invite only grants a Studio role. A
learner can download their data and delete (anonymise) their account.

**Architecture:** allauth (65.19.7, headless) stays the only sign-up path. The adapters lose their
invite branches and gain the 13+ and unverified-account rules. Accepting an invite becomes a
signed-in action in `code_api.accounts.invites`. A new `code_api.accounts.account` module holds
export and anonymise behind `/api/account`. The web app gains Sign up (with the code step), a
reworked Join and an Account page, drawn from the SignUp, Join and Account boards.

**Tech Stack:** Django 6.1, django-allauth 65.19.7 headless, Django Ninja, Celery beat, React 19 +
React Router + TanStack Query, vitest, pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-m8-1-learner-accounts-design.md` (approved
2026-12-03). Boards: `.design/SignUp.dc.html`, `Join.dc.html`, `Account.dc.html`,
`AccountMenu.dc.html`.

## Global Constraints

- Branch `feat/m8-1-learner-accounts` from `main`; one logical change per commit; end commits
  with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Every refusal has a declared code in `packages/code-schema/src/code_schema/diagnostics.yml`, and
  `uv run code-schema diagnostics --write docs/reference/diagnostics.md` follows. New codes:
  - **CA0111** — accepting an invite needs a signed-in account;
  - **CA0112** — the invite is for another address;
  - **CA0113** — deleting an account needs a recent sign-in;
  - **CA0114** — sign-up needs the 13-or-older confirmation.
  - CA0107's `says` narrows to *the address's account already holds a Studio role*.
  - CA0108 is reused for the last active operator's deletion.
- Settings come only from `CODE_*` variables, read in `code_api/config/env.py`.
- `ACCOUNT_EMAIL_VERIFICATION = "mandatory"`, `ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True`,
  `ALLAUTH_TRUSTED_PROXY_COUNT = ENV.trusted_proxy_count` (a new `CODE_TRUSTED_PROXY_COUNT`,
  default `1`; tests and runserver set `0`). `SOCIALACCOUNT_EMAIL_AUTHENTICATION` stays `False`.
- An anonymised account:
  - `email = f"deleted-{public_id}@invalid"`, `name = ""`, unusable password;
  - `role = ""`, `is_active = False`, `deleted_at = now`;
  - its allauth `EmailAddress` and `SocialAccount` rows and its sessions are deleted.
- Unverified accounts are pruned after **7 days**. Codes come from allauth (6 digits; allauth's
  timeout and rate limits).
- No Studio page or endpoint lists accounts with a blank role (invariant 9).
- After any API change: export `apps/api/openapi.json`, then `npm run api-types` in `apps/web`.
  All web query keys go in `apps/web/src/api/queries.ts` (guarded by
  `tests/repo/test_query_keys.py`).
- Screens match their boards. Compare them in a browser at 1440 light and dark.

## Review Focus

- **The invite's address in another case** (invite to `ada@x.org`, account `Ada@X.org`) must
  accept. Task 3 tests it.
- **A deleted account's old address can sign up again** as a new account. Task 5 tests it.
- **A session open in another tab when the account is deleted** must be signed out on its next
  request. Task 5 tests it.
- **A learner opening `/studio/...`** sees the not-for-you state, never an error page or a crash.
  Task 7 tests it.
- **Entering the code after it expired, or a wrong one five times,** says so plainly and offers a
  resend. Task 6 tests it.

---

### Task 1: Open sign-up with email codes and the 13+ box

**Files:**
- Modify:
  - `apps/api/src/code_api/config/settings.py`
  - `apps/api/src/code_api/config/env.py`
  - `.env.example`
  - `apps/api/src/code_api/accounts/adapter.py`
  - `apps/api/src/code_api/accounts/models.py`
  - `packages/code-schema/src/code_schema/diagnostics.yml`
- Create:
  - `apps/api/src/code_api/accounts/forms.py`
  - migration `accounts/00NN_learner_accounts.py`
- Test: `apps/api/tests/test_sign_up.py`

**Interfaces:**
- Produces:
  - `User.age_confirmed_at: DateTimeField(null=True)` and `User.deleted_at: DateTimeField(null=True)`;
  - `forms.SignupForm` with a required `thirteen_or_older: BooleanField` whose `signup(request, user)`
    stamps `age_confirmed_at`;
  - `Env.trusted_proxy_count: int`.

- [ ] **Step 1: Write the failing tests** in `test_sign_up.py`. Use the headless browser client,
      `POST /_allauth/browser/v1/auth/signup`.
  - `test_a_visitor_signs_up_and_must_enter_the_mailed_code`: signup
    `{email, password, thirteen_or_older: true}` → 401 with a pending `verify_email` flow; one mail
    in `mail.outbox` holding a 6-digit code; `POST .../auth/email/verify {key: code}` → 200,
    authenticated. The user has `role == ""` and `age_confirmed_at` set.
  - `test_sign_up_without_the_box_is_refused`: `thirteen_or_older` missing or false → 400, and no
    user is made.
  - `test_an_unverified_account_cannot_sign_in`: sign up, skip the code, then
    `POST .../auth/login` → 401 with a pending `verify_email` flow, not authenticated.
  - `test_a_password_reset_verifies_an_unverified_account`: sign up, skip the code, then reset
    the password through the mailed link or code. The address is verified and the account signs in.
  - `test_allauth_counts_the_address_nginx_saw`: with `ALLAUTH_TRUSTED_PROXY_COUNT=1`, allauth's
    client-IP helper on a request with `X-Forwarded-For: 203.0.113.9, 198.51.100.7` returns
    `198.51.100.7`.
- [ ] **Step 2: Run them, and see them fail.**
  `uv run pytest apps/api/tests/test_sign_up.py -v`. Expected: 403 at signup (sign-up is closed).
- [ ] **Step 3: Implement.**
  - The model fields and the migration.
  - `forms.SignupForm` and `ACCOUNT_SIGNUP_FORM_CLASS`.
  - The verification settings from Global Constraints.
  - `CODE_TRUSTED_PROXY_COUNT` read in `env.py`, default 1, documented in `.env.example`.
  - `AccountAdapter.is_open_for_signup` returns `True`.
  - Until Task 3 removes the rest of the invite branch, `AccountAdapter.save_user` spends a held
    invite if present and otherwise saves a learner.
  - Declare CA0114 in `diagnostics.yml`.
- [ ] **Step 4: Run them, and see them pass**, with `test_invites.py` still green:
  `uv run pytest apps/api/tests/test_sign_up.py apps/api/tests/test_invites.py -q`.
- [ ] **Step 5: Commit** `feat: open sign-up to learners, verified by an emailed code (#524)`.

### Task 2: GitHub sign-up: the 13+ confirmation and unverified accounts

**Files:**
- Modify:
  - `apps/api/src/code_api/accounts/adapter.py` (`SocialAccountAdapter`)
  - `apps/api/src/code_api/accounts/api.py`
- Test: `apps/api/tests/test_sign_up_github.py`, built on the GitHub sign-in helpers already in
  `test_invites.py` and `test_allauth.py` (copy the pattern, do not import across test files).

**Interfaces:**
- Produces:
  - `POST /api/account/age` (CSRF, no auth) sets the session key `code_age_confirmed` to an ISO
    time, and answers 204;
  - `SocialAccountAdapter.is_open_for_signup -> True`.

- [ ] **Step 1: Write the failing tests.**
  - `test_github_sign_up_needs_the_confirmation_first`: a new GitHub login without `POST
    /api/account/age` is refused with CA0114, and no user is made.
  - `test_github_sign_up_after_the_confirmation_makes_a_verified_learner`: the role is `""`, the
    address is verified, and `age_confirmed_at` is set.
  - `test_github_without_a_verified_address_is_refused`.
  - `test_github_never_takes_over_a_verified_account`: an existing verified password account with
    the same address → refused, and the existing account is untouched.
  - `test_github_replaces_an_unverified_account_with_its_address`: the unverified user is deleted
    and the GitHub user is made.
  - `test_an_existing_github_user_signs_in_without_the_confirmation`.
- [ ] **Step 2: Run them, and see them fail.**
  `uv run pytest apps/api/tests/test_sign_up_github.py -v`.
- [ ] **Step 3: Implement** the endpoint and the adapter rules: the confirmation is read and
      popped in `save_user` for new accounts only; verified-address checks go in `pre_social_login`.
- [ ] **Step 4: Run them, and see them pass**, with `test_invites.py` and `test_allauth.py`.
- [ ] **Step 5: Commit** `feat: GitHub sign-up for learners, confirmed 13+ and never over a verified account (#524)`.

### Task 3: Invites grant roles

**Files:**
- Modify:
  - `apps/api/src/code_api/accounts/invites.py`
  - `apps/api/src/code_api/accounts/api.py`
  - `apps/api/src/code_api/accounts/adapter.py`
  - `apps/api/src/code_api/accounts/management/commands/invite_operator.py` (the mail and output
    wording only)
  - `diagnostics.yml`
- Test: `apps/api/tests/test_invites.py`. Rewrite the sign-up-through-invite tests, keep the
  rest.

**Interfaces:**
- Consumes: Task 1's open sign-up.
- Produces:
  - `invites.accept(invite: Invite, user: User) -> User`, which raises `invites.NotPending`,
    `invites.WrongAddress` or `invites.AlreadyAMember`;
  - `POST /api/invites/{token}/accept` → 200 `MeOut` / 401 CA0111 / 403 CA0112 / 409 CA0107 /
    410 CA0104–6;
  - `invites.mint` raises `AlreadyAMember` only when the address's account holds a role.
- Removed: `invites.SESSION_KEY`, `hold`, `held`, and `adapter._held_or_forbidden` and `_spend`.

- [ ] **Step 1: Write the failing tests.**
  - `test_a_signed_in_learner_accepts_an_invite_to_their_address`: the role is set and the invite
    is used.
  - `test_the_invites_address_matches_whatever_its_case` (Review Focus).
  - `test_accepting_signed_out_is_401_ca0111`.
  - `test_accepting_from_another_address_is_403_ca0112`: the role is unchanged and the invite stays
    pending.
  - `test_a_member_with_a_role_cannot_accept_409_ca0107`.
  - `test_an_operator_may_invite_a_learners_address`.
  - `test_inviting_a_member_is_409`: the address's account holds a role.
  - `test_accepting_twice_at_once_grants_once`: replaces the race test.
  - Delete: `test_an_accepted_invite_opens_sign_up_with_its_role`,
    `test_without_an_invite_sign_up_is_refused`, `test_sign_up_must_use_the_invites_email` and
    `test_an_invite_that_expires_after_accepting_is_refused`.
- [ ] **Step 2: Run them, and see them fail.** `uv run pytest apps/api/tests/test_invites.py -v`.
- [ ] **Step 3: Implement.**
  - `accept`: one transaction, `_team_change()` lock, `select_for_update` on the invite and the
    user.
  - Strip the adapters to D1 and D2: no invite logic remains in `adapter.py`.
  - The invite mail reads: *Open this link, sign in or create an account with this address, then
    accept.*
- [ ] **Step 4: Run them, and see them pass:**
  `uv run pytest apps/api/tests/test_invites.py apps/api/tests/test_sign_up.py apps/api/tests/test_sign_up_github.py apps/api/tests/test_team.py -q`.
- [ ] **Step 5: Commit** `feat: an invite grants its role to the signed-in account with its address (#524)`.

### Task 4: Prune unverified accounts

**Files:**
- Create:
  - `apps/api/src/code_api/accounts/tasks.py`
  - `apps/api/src/code_api/accounts/account.py` (begun here with `unverified()`; Task 5 adds to it)
- Modify: the beat schedule (where `code_api/celery.py` declares periodic tasks)
- Test: `apps/api/tests/test_prune_unverified.py`

**Interfaces:**
- Produces:
  - `accounts.tasks.prune_unverified() -> int` (the number deleted), scheduled daily;
  - `accounts.account.unverified() -> QuerySet[User]`: accounts with a blank role, no verified
    `EmailAddress`, no `SocialAccount`, made more than 7 days ago, and not deleted.

- [ ] **Step 1: Write the failing test.**
  `test_accounts_unverified_for_seven_days_are_deleted`: an 8-day-old unverified learner is
  deleted. A 6-day-old one, a verified one, a GitHub one and an unverified one with a role all stay.
  The task returns 1.
- [ ] **Step 2: Run it, and see it fail.**
- [ ] **Step 3: Implement** the query, the task and the daily beat entry.
- [ ] **Step 4: Run it, and see it pass.**
- [ ] **Step 5: Commit** `feat: delete accounts left unverified for seven days (#524)`.

### Task 5: The account API: read, rename, export, delete

**Files:**
- Create: `apps/api/src/code_api/accounts/account_api.py` (router at `/api/account`)
- Modify:
  - `apps/api/src/code_api/accounts/account.py` (export and anonymise, no HTTP)
  - `apps/api/src/code_api/api.py`
  - `diagnostics.yml` (CA0113)
- Test: `apps/api/tests/test_account_api.py`

**Interfaces:**
- Produces:
  - `account.export(user: User) -> dict[str, Any]`:
    `{"format": 1, "account": {...}, "age_confirmed_at", "invites": [{"role", "accepted_at"}]}`.
    M8.2 adds `"evidence"`.
  - `account.anonymise(user: User) -> None`, per Global Constraints.
  - `GET /api/account` → `AccountOut{name, email, role, created_at, methods: list["password" | "github"]}`.
  - `PATCH /api/account {name}` → `AccountOut`.
  - `GET /api/account/export` → JSON with `Content-Disposition: attachment; filename="comeni-code-<YYYY-MM-DD>.json"`.
  - `POST /api/account/delete` → 204 / 401 CA0101 / 403 CA0113 (no recent sign-in, by allauth's
    `did_recently_authenticate`) / 409 CA0108 (the last active operator).

- [ ] **Step 1: Write the failing tests.**
  - `test_an_account_reads_and_renames_itself`.
  - `test_the_export_holds_only_this_account`: a second user's data is absent.
  - `test_delete_needs_a_recent_sign_in_ca0113`.
  - `test_delete_anonymises_and_studio_history_keeps_its_rows`: an operator's own draft, a
    revision and a skeleton import (`PROTECT`) survive and point at the tombstone; the email is
    `deleted-<public_id>@invalid`; the user is not active.
  - `test_the_last_active_operator_cannot_delete_409_ca0108`.
  - `test_a_deleted_address_can_sign_up_again` (Review Focus).
  - `test_a_tab_open_when_the_account_is_deleted_is_signed_out` (Review Focus): a second client's
    session, then `GET /api/me` → `user: null`.
  - `test_studio_lists_no_learners`: `GET /api/studio/team/members` holds no blank-role account.
- [ ] **Step 2: Run them, and see them fail.**
  `uv run pytest apps/api/tests/test_account_api.py -v`.
- [ ] **Step 3: Implement** `account.py` and `account_api.py`. Delete sessions by scanning the
      `Session` store for the user's id (the database session backend).
- [ ] **Step 4: Run them, and see them pass.** Then export `openapi.json` (command in CLAUDE.md)
      and `uv run code-schema diagnostics --write docs/reference/diagnostics.md`.
- [ ] **Step 5: Commit** `feat: an account reads, exports and anonymises itself (#524)`.

### Task 6: Web: sign up and the code step

**Files:**
- Create:
  - `apps/web/src/account/SignUpPage.tsx` and `SignUpPage.test.tsx`
  - `apps/web/src/account/VerifyEmail.tsx` (the code step, also shown when sign-in returns a
    pending `verify_email` flow)
- Modify:
  - `apps/web/src/api/auth.ts`: `signUp(email, password, thirteenOrOlder)`, `verifyEmail(code)`,
    `resendCode()`, `confirmAge()`
  - `apps/web/src/account/SignInPage.tsx`: the "Create an account" link to `/sign-up`; the
    verify step on a pending flow
  - `apps/web/src/account/ProviderButtons.tsx`: a `disabled` prop
  - `apps/web/src/App.tsx`: the `/sign-up` route
  - `HEADLESS_FRONTEND_URLS["account_signup"]` in `settings.py`: becomes `/sign-up`
- Delete: `apps/web/src/account/NotYet.tsx` and its uses.

**Interfaces:**
- Consumes: Task 1's and Task 2's endpoints.
- Produces: `/sign-up?next=` returns to `next` (through `safeNext`) once signed in.

- [ ] **Step 1: Write the failing tests** in `SignUpPage.test.tsx`.
  - `the GitHub button waits for the box`: disabled until ticked; on click it posts
    `/api/account/age` before `continueWith`.
  - `sign-up sends the box and shows the code step`.
  - `a right code signs in and returns to next`.
  - `a wrong or expired code says so and offers a new one`: allauth's 400 → *That code doesn’t
    match, or it has expired.* (Review Focus).
  - `sign-in with an unverified account shows the code step`.
- [ ] **Step 2: Run them, and see them fail.** `npx vitest run src/account`.
- [ ] **Step 3: Implement** to the SignUp board's three columns.
- [ ] **Step 4: Run them, and see them pass.** Then `npm run lint`, `npm run typecheck`, `npm test`.
- [ ] **Step 5: Commit** `feat(web): sign up as a learner, with the emailed code (#524)`.

### Task 7: Web: Join, Account and the account menu

**Files:**
- Modify:
  - `apps/web/src/account/JoinPage.tsx` and its test: the three states of the Join board
  - `apps/web/src/layout/` account menu: *Account*
  - `apps/web/src/App.tsx`: `/account`
  - `apps/web/src/api/queries.ts`: `queryKeys.account` and `useAccount()`
  - the Studio gate's refused state, for a learner (Review Focus)
- Create:
  - `apps/web/src/api/account.ts`: `fetchAccount`, `renameAccount`, `exportUrl`, `deleteAccount`
  - `apps/web/src/account/AccountPage.tsx` and its test

**Interfaces:**
- Consumes: Task 3's accept endpoint and Task 5's `/api/account`.
- Produces: none for later tasks.

- [ ] **Step 1: Write the failing tests.**
  - The Join page:
    - signed in with the matching address shows **Accept**, which posts accept and then lands in
      Studio;
    - another address shows the sign-out offer;
    - signed out offers Sign in and Create an account, each with `next=/join/<token>`.
  - The Account page:
    - it shows the name, email, role and methods; the name can be edited;
    - Download links `/api/account/export`;
    - Delete asks for reauthentication (allauth's `POST .../auth/reauthenticate` with the
      password), then posts delete, then shows signed out;
    - for the last operator, the 409 reads as the board's note.
  - `a learner opening /studio sees it is for the team`: no error state.
- [ ] **Step 2: Run them, and see them fail.**
- [ ] **Step 3: Implement** to the Join, Account and AccountMenu boards.
- [ ] **Step 4: Run them, and see them pass**, with lint, typecheck, tests and build.
- [ ] **Step 5: Commit** `feat(web): Join grants a role, and an Account page to export or delete (#524)`.

### Task 8: Acceptance against the done-when and the boards

**Files:**
- Create: `docs/notes/journal/2026-12-0N-m8-1-build.md`

- [ ] **Step 1: Run the full gate with CI's env**: pytest, ruff, format, mypy, `manage.py check`,
      `makemigrations --check`, and in `apps/web` lint, typecheck, test and build. Expected: all
      pass.
- [ ] **Step 2: Walk the done-when in a browser** on the Compose stack. Mail prints to the console:
      read the code from `docker compose logs api`.
  - sign up with email and the code;
  - sign up with GitHub, if a client is configured; otherwise note it as unverified;
  - a learner refused from Studio;
  - an invite accepted, and one refused from the wrong account;
  - export, then delete;
  - the last operator refused.
- [ ] **Step 3: Compare** Sign up, Join and Account with their boards at 1440 light and dark.
      Fix the differences.
- [ ] **Step 4: Write the journal entry** (the README's four sections). Open the PR; it closes #524.
- [ ] **Step 5: Commit** `docs(journal): M8.1 learner accounts`.
