# M8.1 — Learner accounts

Part of M8 (#523, this part #524). The parts list is in the journal entry of 2026-12-03 on M8's
parts.

## Why

Learners get accounts so their progress (M8.2's evidence) follows them across browsers and
devices. The operator chose this as more intuitive than a browser-only record. Learning still
needs no account (T10.2): an account adds keeping, never access.

The operator asked for the shape that is best long term, and said anything built so far may
change while Code is in development. So this part also takes invites out of sign-up.

## Goals

- **Anyone 13 or older can sign up**, with email and password or with GitHub. Every account has a
  verified address.
- **An invite grants a Studio role to an account.** It is no longer a way to create one.
- **A learner can download their data and delete their account.**

**Non-goals:** ORCID (it joins the provider table later, unchanged); changing one's email;
passkeys and two-factor sign-in; anything about evidence itself (M8.2).

**Anti-goals:** Studio showing a learner's account or activity (invariant 9); any sign-up that
leaves an address unverified; two sign-up paths to keep secure.

## Approaches

1. **One sign-up for everyone; an invite grants a role (chosen).** Sign-up never looks at
   invites. Accepting an invite is a separate step for a signed-in account whose verified email
   matches the invite. Staff are learners with a role.
2. *Sign-up stays tied to invites, and is opened for learners when no invite is held.* It is less
   change now, but every sign-up stays two-shaped: the invite's forced address, spending the
   invite inside the adapters, and GitHub's overrides (the source of #161 and #163). Rejected as
   worse long term.
3. *A separate learner sign-up endpoint, or a separate learner table.* That means two auth flows
   or two kinds of user, and a learner who joins the team would need migrating. Rejected.

## Decisions

### D1. Sign-up and verification

- **Sign-up is always open** through allauth's headless API.
  - `AccountAdapter.is_open_for_signup` and `SocialAccountAdapter.is_open_for_signup` return
    `True`.
  - A new account has a blank role, which is a learner.
- **Email and password accounts verify their address with a code.**
  - `ACCOUNT_EMAIL_VERIFICATION = "mandatory"` and `ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED =
    True`, so allauth mails a 6-digit code.
  - The account cannot sign in until the code is entered.
  - Mail goes to the console in development and over SMTP when `CODE_SMTP_HOST` is set.
- **GitHub accounts take GitHub's verified primary address as verified.**
  - GitHub with no verified address is refused, with words saying so.
  - `SOCIALACCOUNT_EMAIL_AUTHENTICATION` stays `False`: GitHub never signs a person into an
    existing account by matching its email.
  - If GitHub's address belongs to a **verified** account, sign-up is refused: *Sign in with your
    password; that address has an account.* Connecting GitHub to an existing account is out of
    this part.
- **An unverified account never blocks anyone** (the builder check's question; my call). Anyone
  can sign up with another person's address and never enter the code, so:
  - a GitHub sign-up whose verified address matches an unverified account deletes that account
    and goes ahead;
  - a password reset for the address verifies it, and the owner takes the account over;
  - a beat task deletes accounts left unverified for 7 days, with no evidence kept;
  - invites ignore unverified accounts, because accepting needs a verified address anyway.
- **Rate limits count per person.**
  - Set `ALLAUTH_TRUSTED_PROXY_COUNT = 1`, so allauth's limits (sign-up, sign-in, code attempts,
    reset) key on the address nginx saw, as `request_api.client_address` does since #501.
  - allauth's default limits stand.

### D2. 13 or older

- `User.age_confirmed_at`, a timestamp, is set at sign-up. A birth date is not collected: it is
  more personal data than the rule needs.
- **Password sign-up:** a custom signup form (`ACCOUNT_SIGNUP_FORM_CLASS`) adds a required
  `thirteen_or_older` boolean. Unticked refuses the sign-up.
- **GitHub sign-up:**
  - The page posts `POST /api/account/age` before the redirect, which records the confirmation in
    the session.
  - `SocialAccountAdapter.save_user` refuses a new account without that confirmation, and stamps
    `age_confirmed_at` from it.
  - Signing in to an existing GitHub-linked account needs no confirmation.
- Accounts made before this part get `age_confirmed_at` = null; they are staff, invited by a
  person.

### D3. Invites grant roles

- **Minting.**
  - `invites.mint` no longer refuses an address that has an account.
  - It refuses an address whose account already holds a role (`AlreadyAMember`): change that on
    the Team page.
  - The mail says: open the link, sign in or create an account with this address, then accept.
- **Accepting.**
  - `POST /api/invites/{token}/accept` requires a signed-in account (401 otherwise) whose verified
    primary email equals the invite's address, compared case-insensitively. A mismatch is 403,
    with a code saying *sign in with the address the invite was sent to*.
  - One transaction locks the invite and the user, checks the invite is pending, sets the role and
    spends the invite.
  - An account already holding a role is refused; that is a Team-page change.
- **What goes:**
  - the session-held invite (`invites.SESSION_KEY`, `hold`, `held`);
  - `_held_or_forbidden` and `_spend`;
  - the address forcing in `clean_email` and `populate_user`;
  - the invite branch in `SocialAccountAdapter.save_user`.
  - The adapters keep only D1's and D2's hooks, and the HeadlessAdapter's `public_id`.
- **`invite_operator`** still mints the first operator's invite. That person signs up like anyone,
  then accepts.
- **Invite states and codes (CA0104–CA0106) stay.** New refusals take new CA01xx codes in
  `diagnostics.yml`.

### D4. The account page, export and delete

- **`GET /api/account`** returns the signed-in account: name, email, role, when it was made, and
  which sign-in methods it has (password, GitHub).
- **`PATCH /api/account`** changes the display name only.
- **`GET /api/account/export`** returns a JSON file named `comeni-code-<date>.json`.
  - It holds `format: 1`, the account fields above, `age_confirmed_at`, and accepted invites (role
    and date).
  - M8.2 adds the evidence log under `evidence`.
  - It never includes another person's data, or staff work: drafts are in Studio and in the
    content repository's history.
- **`POST /api/account/delete` anonymises the account** (the builder check's question; my call).
  - It needs a recent reauthentication, through allauth's headless reauthenticate flow (password,
    or a fresh GitHub sign-in), and is refused without one.
  - **One path for everyone.** The user row stays as a tombstone:
    - `email` becomes `deleted-<public_id>@invalid`, `name` is cleared, and the password is made
      unusable;
    - the role is cleared, `is_active` becomes false, and `deleted_at` is set;
    - their allauth email addresses, social accounts and sessions are deleted, and so is their
      evidence (M8.2).
  - Studio's history keeps its rows: drafts, revisions, review events, decisions, and skeleton
    owners (`PROTECT`) still point at the tombstone, shown as *Former member*. So "nobody approves
    what they drafted" stays checkable.
  - **Refused only for the last active operator**, the rule the Team page already enforces. Staff
    may delete their own accounts; their open assignments show *Former member* until reassigned,
    as with a deactivated member.
  - Rejected: a hard delete (it breaks `PROTECT` and loses review history), and refusing deletion
    to anyone with Studio history (a person could never leave).
- **Studio never lists learners.** The Team page already lists only accounts with a role, and no
  new Studio page or endpoint lists accounts.

### D5. Pages

New boards come first (`.design/build_pages.mjs`), in light at 1440 and in dark, compared with the
canvas.

- **`/sign-up`, a new board (SignUp):**
  - email, password, the 13+ box;
  - the GitHub button, disabled until the box is ticked;
  - a link to sign in.
- **The code step:**
  - after sign-up, and when an unverified account tries to sign in;
  - one field for the code, resend (rate-limited), and wrong or expired codes said plainly.
- **`/sign-in`:** a "Create an account" link. The `NotYet` card ("you need an invite") goes.
- **`/join/:token`:** it shows the invite.
  - Signed in with the matching address: **Accept**.
  - Signed in with another address: says which address it is for, and offers sign-out.
  - Signed out: **Sign in** and **Create an account**, each returning to the invite through `next`.
- **`/account`, a new board (Account):**
  - name (editable), email, role, sign-in methods;
  - **Download my data**;
  - **Delete account**, behind reauthentication and a confirmation.
  - The last active operator sees why deleting is unavailable.
- **The account menu** gains *Account*. *Studio* still shows only with a role.
- Learners never see Studio links. `useMe` already gives the role.

## Done when

- A visitor signs up with email, password and the 13+ box, enters the mailed code, and is signed in
  as a learner. A sign-up without the box, or a sign-in before the code, is refused.
- A visitor signs up with GitHub after ticking the box, and is a learner.
- A learner opening `/studio` is refused (CA0102), and appears on no Studio page.
- An operator invites a learner's address. The learner signs in, accepts, and has the role. An
  invite accepted from the wrong account is refused.
- A learner downloads their data and deletes their account; the row is anonymised and Studio's
  history still reads *Former member*. The last active operator cannot delete theirs.
- An unverified account does not block the address's owner from signing up with GitHub, or from
  taking it over by password reset.
- allauth's rate limits key on the client address behind nginx.

## Left to the builder

- Wording, layout details within the boards, and exact CA codes.
- How the web app walks allauth's headless flows (`pending` flows for the code and
  reauthentication), and their tests.
- Migrating existing invite tests to the new flow, and removing the dead ones.
