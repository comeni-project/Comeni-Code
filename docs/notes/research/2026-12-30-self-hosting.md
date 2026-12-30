# Self-hosting Code: what the best do, and what we lack

- Date recorded: 2026-12-30
- Status: research and a recommendation; nothing built. The parts list is argued in the journal.
- Method: each project's own install, backup and sign-in documents read on this date, Comeni Labs'
  released launcher read in full, and every gap below traced in this repository's code. No
  install of another product was timed or tested.

**The question.** One institution, one install: a lab, school or university runs its own copy, with
its own address, database and accounts. It should also work with no internet, as Kolibri does.

## Who does each thing best

| Concern | Best example | What to take |
|---|---|---|
| Release files | Immich | The Compose file and `example.env` are attached to each release; one variable pins the version |
| Guided install | Discourse, Labs | One command; asks for the domain and admin email; certificates are automatic |
| Existing proxy | Plausible | HTTPS is optional: set the ports for automatic certificates, or run behind a proxy |
| Required secrets | authentik | Compose refuses to start without them (`${VAR:?}`) |
| Backup and restore | Immich, Nextcloud AIO | Daily by default; a restore point first, health check after, roll back on failure |
| Support promise | Moodle | Published end dates; long-term releases get 36 months of security fixes |
| Content and offline | Kolibri | Content is a versioned package, from the internet, a neighbour on the network or a USB drive |
| Sign-in | allauth's OpenID Connect | One generic provider covers any compliant server |

Immich supports no downgrade and backports nothing. For a team our size that is the honest
promise; Moodle's is not affordable.

## What blocks us today

Four rounds of reviewers traced the plan through the code; the main session checked their major findings.
**Read** means the code path was followed; **ran** means a small check was run; **reasoned** means neither. No
install, restore or upgrade was tried. Paths are under `apps/api/src/code_api/` unless they say otherwise.

### Releases and install

| # | Gap | Basis |
|---|---|---|
| 1 | Nothing is released: no tags or published images; the manifests say `0.0.0`, the API `0.1.0` | read |
| 2 | Compose is for one laptop: it builds from source and fixes the password, hosts and origin; no `restart:` | read |
| 3 | A real hostname stops the stack: `health/probe.py` asks for `127.0.0.1`, Django refuses that host with 400, and `web` waits for a healthy API | read |
| 4 | Behind a TLS proxy the scheme is wrong (`ops/nginx/default.conf` sends `$scheme`), so provider redirects are built as `http` | read |
| 5 | There, everyone shares one hourly limit: `rates.client_address` takes the last forwarded address, the outer proxy's, and ignores `CODE_TRUSTED_PROXY_COUNT`. A campus behind one address meets the limits even when this is right | read |
| 6 | The example secret key is public and accepted, cookies are not `Secure`, and nothing refuses either | read |
| 7 | A blank optional setting counts as set: blank SMTP, GitHub and App values switch those on, and a blank content root is `.` | ran |
| 8 | Labs' generator makes secrets Code refuses: 48 characters where 50 are needed, and not a Fernet key | ran |
| 9 | Without SMTP nobody can verify an address or reset a password (the code is in the API's log), and an invite's link is mailed, never shown. Only `createsuperuser` works | read |
| 10 | Labs' folder, command and pointer file would be shared if copied; a release named `comeni-code` shares the development project's volumes | read |
| 11 | A tab open across an upgrade asks for a script that is gone and is sent `index.html` instead | read |
| 12 | The images carry no licence notices for what they redistribute | read |

### Content

| # | Gap | Basis |
|---|---|---|
| 13 | Following public content needs a GitHub App. An anonymous reader is limited to 60 requests an hour **an address**, and we ask 12 times an hour, so five installs on one campus use it up | read |
| 14 | A node carries `schema: 1`, but content as a whole does not say which app it needs. (The first version of this note said nodes carry no version; that was wrong) | read |
| 15 | **Upgrading does not cure an install that was too old.** `_refused_before` remembers the commit, not the validator, so the head is not tried again; if the document format changed too, no build is readable (503), and rows that no longer parse raise an error (500), since `content/live.py` reads every row first | read |
| 16 | No install keeps the content's files: the checkout is temporary. So nothing can be rebuilt without the network, or exported | read |
| 17 | A fresh install of an older release may get no content: the index is all or nothing, and it has no last good build | read |
| 18 | An install that follows our repository cannot land: Studio lets people draft and approve, then refuses (CA0301) | read |
| 19 | A folder source has no head, so it rebuilds and adds an `IndexBuild` row every 300 s | read |

### Learner data

| # | Gap | Basis |
|---|---|---|
| 20 | **After a restore, a browser does not resend answers the backup missed**: they are marked *sent*. It also skips other devices' entries until the server passes the old `seq` | read |
| 21 | If the restore signs the learner out, `dropSent` **deletes** those answers first. Resending alone does not fix 20 | read |
| 22 | **A wrong clock loses answers.** An entry over a day ahead of the server is refused, and the browser marks a refused entry *sent* | read |
| 23 | Plain HTTP on a network: `learner/log.ts` needs `crypto.randomUUID()`, offered only on HTTPS or `localhost`, so answers fail to record | read |
| 24 | A restore undoes deletions, deactivations, role changes, password changes and ended sessions | read |
| 25 | Migrations were rewritten in place (`2ba00d3`, `5dfa133`): right before a release, fatal after one | read |

### Accounts

| # | Gap | Basis |
|---|---|---|
| 26 | A person who left can reset a password and stay; a new holder of the address can take the old account | read |
| 27 | An existing account cannot move to the institution's sign-in: the same address is refused, and there is no *connect* | read |
| 28 | A first sign-in by provider fails from the Sign in page: only Sign up records the age confirmation | read |
| 29 | Sign-up is decided in two places with different rules, and an invite no longer creates an account | read |
| 30 | If the provider breaks, the only operator is locked out: `invite_operator` refuses a member | read |
| 31 | An address the provider does not mark verified is refused; allauth reads a missing claim as false | read |
| 32 | Operators cannot see or deactivate a learner's account | read |
| 33 | Deleting an account asks a provider user to *Sign in with GitHub again*, whatever their provider | read |
| 34 | The 13+ rule (tutor spec T10.2) meets schools, which have younger pupils | read |
| 35 | The product's name is fixed in the title, mark, invites, sender and landing page | read |

### Found in the second round

| # | Gap | Basis |
|---|---|---|
| 36 | Everyone signed out on one browser shares one log: a second person inherits what the first *knows*, and the next account to sign in keeps it all | read |
| 37 | An invite's token is in the path, so the API's access log holds it; with no SMTP, reset links print to the same log | read |
| 38 | After a restore, a spent or withdrawn invite works again: its state is in the restored database | read |
| 39 | On an install that follows us, a learner's topic request can never be fulfilled, though the page says to check back | read |
| 40 | A former member's address stays held, so the next person with it cannot join; nothing reactivates an account | read |
| 41 | SMTP is STARTTLS only: port 465 and plain internal relays fail | read |
| 42 | Compose fixes our own Postgres, and options in the database URL, such as `sslmode`, are dropped | read |
| 43 | An install has no way to hear of a security release, and `SECURITY.md` names no supported version | read |
| 44 | The ruleset covers the default branch only, so any pushed tag could release | read |
| 45 | Disabling a person at a provider does nothing here: a session lasts up to 14 days, and an old password still works | read |
| 46 | A lesson's id is its folder's name, and evidence, drafts, tracks and requests all store it, so a renamed lesson is a new one to them | read |

### Found in the third round

| # | Gap | Basis |
|---|---|---|
| 47 | A deleted question's id is given to the next one (`freeId`), so an old right answer counts for a question never seen | read |
| 48 | `index.html` is sent with no caching rule, so a returning visitor may open the old release for days and ask for scripts that are gone | read; browser behaviour reasoned |
| 49 | Nothing tells an open tab that the app is newer | read |
| 50 | Limits count signed-in people by address, so a lab of twenty shares 120 exercise calls an hour | read |
| 51 | `content_digest` covers node folders only: a stray file that refuses a build does not change it, so it cannot say *unchanged* | ran |
| 52 | With one index of published content, a node landed but not published cannot be linked to or corrected | read |
| 53 | The content repository's ruleset covers branches only, so anyone who can write there, Studio's App included, could tag a version | ran |
| 54 | An invite still works after the operator who made it is deactivated | read |
| 55 | Deleting an account leaves its address on its invites, and expired sessions are never cleared | read |
| 56 | Sessions are in the database, so a backup is a working sign-in as anyone, beside the keys that seal the rest | read |
| 57 | Redis has no password, and Django unpickles what the cache holds: anything on that network could run code in the API | read |
| 58 | The API's image has no `pg_dump`, and one older than the server's version refuses to run | read |
| 59 | An outbound proxy set Docker's usual way sends the health probe to the proxy, so the site never starts | ran, by a reviewer |
| 60 | Older code starts on a newer database, and `migrate` runs with no backup when the launcher is not used | read |
| 61 | A new version of the browser's store closes it in older tabs, and an older app cannot open it: both then keep answers in memory only | read |
| 62 | After a change of document format, a draft opened before `main` moved is dropped (CA0308) though its node is unchanged | read |
| 63 | A draft keeps its folder's path, so a rename drops it as *changed on main* | read |
| 64 | A server on a campus network cannot get an automatic certificate the usual way, since nothing outside can reach it | reasoned |

### Found in the fourth round

| # | Gap | Basis |
|---|---|---|
| 65 | A batch of answers names no account. A tab still showing one person, after another signs in from a second tab, sends the first one's answers into the second one's account | read, not tried in a browser |
| 66 | With a clock running behind, *I know this* sorts before an older *forgotten*, and the node stays not known | ran, by a reviewer |
| 67 | The route page sends what a learner knows and has forgotten in the address of a GET request, which gunicorn logs | read |
| 68 | Deleting an account keeps the row, so a Studio member's private assistant chats survive, and the export leaves them out, while the page says *everything* | read |
| 69 | Health asks only the database, Redis and the worker: a site with no content reports itself well | read |
| 70 | A container image is private when first published, which a signed-in workflow would not notice | read, in GitHub's documents |
| 71 | A change of role and a deactivation record nobody as their author | read |
| 72 | A failed backup or a refused package has no place where an operator would see it | reasoned |
| 73 | Named tracks and connecting text exist only in our database, so no package carries them | read |
| 74 | The web container's health check uses `wget`, which obeys an outbound proxy and follows a redirect to HTTPS | read, by a reviewer |
| 75 | The server rewrites dates: `10:00:00.000Z` returns as `10:00:00Z`, which sorts after `10:00:00.500Z` | ran |
| 76 | The worker starts one process per processor, and container logs have no size limit | read |
| 77 | A node's problem always has the id `problem`, so a replaced problem inherits the old one's right answers | read |

### What the fourth round made simpler

| Was | Now | Given up |
|---|---|---|
| an epoch, corrected dates, waiting by app version | a fingerprint compared on both sides; dates never before the log | after a restore, one full resend |
| a random id, `formerly` in each node | the first name is the id; one file of renames | an old name stays visible in authors' files and exports |
| two indexes in one app | one per site | authors and learners on one site |
| a signed list, lowest version, our own key | a GitHub release nobody can change, tried by the validator | protection if our GitHub account is taken |
| invites and two kinds of link | an operator adds a person; one password link | accepting a role; links last three days |
| an accounts file beside the backups | hourly backups, and an operator's check after a restore | up to an hour of account changes |
| a launcher | a Compose file and a short script | the launcher's checks of the machine |
| a database copy for upgrades, another path for restores | one act for both | nothing known; untried |
| the proxy's address | the number of proxies | someone who reaches our port directly can forge an address |

**Weighed and refused:** content only inside app releases (every correction would need an upgrade), requiring SMTP, temporary passwords, counting answers instead of
comparing them, ordering by the server's sequence, one image, no Redis, and `CREATE DATABASE … TEMPLATE`, which a single open connection stops.

**A complete backup** is the database (images included), the settings file, the ChatGPT token folder, the
stored content package, the release's version and any certificates. Labs' `backup` saves only the
database and has no `restore`: do not copy that.

## Offline, as Kolibri does it

Kolibri imports content from the internet, a peer on the network, or a drive exported by another
install, and shows what an update adds, changes and deletes before applying it.

| Level | What it means | State |
|---|---|---|
| **A. The server has no internet** | A school runs Code on its own network | Partly: fonts and figures are served locally, but gaps 15, 16, 22 and 23 stand in the way |
| **B. The learner's device loses the network** | A route continues on a train | Half: evidence is written in the browser first and synced later, but pages are not kept |
| **C. Servers exchange learner records** | Kolibri's facility sync | Nothing, and out of scope |

What level A still needs:

- **The content package as a file**, and the images as a file (`docker save`).
- **A checksum is not enough.** It finds damage, not tampering. The first release relies on GitHub's unchangeable
  releases for that; our own signature comes before the first outside lab.
- **Encryption without the internet.** Issuing and renewing a public certificate needs it. Over plain
  HTTP, passwords and session cookies would cross the school's Wi-Fi readable by anyone on it
  (reasoned). Answers belong to one address, so HTTP learning cannot join an HTTPS account.
- **Shared devices** (gap 36), which is how most pupils without accounts would use it.
- **Honest outside resources.** Videos and readings elsewhere will not open; they say *needs
  internet*. Kolibri carries its videos because its channels hold the files; we link (invariant 13).
  Copying openly licensed files needs its own spec.

Level B needs a service worker, which needs HTTPS. It is worth building after A.

## Rejected

- **Many institutions on one server.** Moodle itself advises separate sites where data must be
  physically separate. It would touch every table.
- **Kubernetes, or native Windows and macOS installers, now.** Compose covers the first installs.
- **An admin container holding the Docker socket** (Nextcloud AIO's shape). Code does not need the
  socket, and going without it is a security advantage over Labs.
- **SAML now.** allauth supports it, but OpenID Connect comes first; a bridge covers eduGAIN.
- **LTI now.** Later, launch only: sending grades would break *never a grade*.

## Sources

- [Immich Compose file](https://github.com/immich-app/immich/blob/main/docker/docker-compose.yml),
  [upgrading](https://github.com/immich-app/immich/blob/main/docs/docs/install/upgrading.md),
  [backup and restore](https://github.com/immich-app/immich/blob/main/docs/docs/administration/backup-and-restore.md)
- [Discourse install](https://github.com/discourse/discourse/blob/main/docs/INSTALL-cloud.md);
  [Plausible CE](https://github.com/plausible/community-edition);
  [authentik's Compose file](https://goauthentik.io/docker-compose.yml);
  [Nextcloud AIO](https://github.com/nextcloud/all-in-one)
- [Kolibri: channels and resources](https://kolibri.readthedocs.io/en/latest/manage/resources.html),
  [facilities](https://kolibri.readthedocs.io/en/latest/manage/facilities.html)
- [Moodle releases](https://moodledev.io/general/releases),
  [multi-tenancy](https://docs.moodle.org/503/en/Multitenancy)
- [allauth OpenID Connect](https://docs.allauth.org/en/dev/socialaccount/providers/openid_connect.html);
  [Entra's email claim](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/the-false-identifier-anti-pattern/3846013)
- [MDN: randomUUID needs a secure context](https://developer.mozilla.org/en-US/docs/Web/API/Crypto/randomUUID)
- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https);
  [GitHub rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
- Comeni Labs: `ops/release/comeni.in`, `ops/release/install.sh.in`, `.github/workflows/release.yml`
