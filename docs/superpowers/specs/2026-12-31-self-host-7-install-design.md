# Self-hosting part 7: install

Part 7 of #624 (#631). It takes what part 6 releases and makes it a running site. The gaps, by number, are in
[the research](../../notes/research/2026-12-30-self-hosting.md): 2, 8, 10, 42, 69, 72, 73. Built under the operator's standing
approval of 2026-12-31 ("you can merge plan and build until you finish"); what is decided here is listed for them to read.

## What an institution does

```
curl -fsSL https://github.com/comeni-project/Comeni-Code/releases/download/release-7/comeni-code-site.tar.gz | tar xz
cd comeni-code-site
cp env.example .env          # then set the address and who runs the site
docker compose up -d --wait
docker compose exec api python apps/api/manage.py createsuperuser
```

Then it signs in and adds people. Nothing else is needed for a site whose name points at the server.

## Decisions

**I1. The release carries one archive**, `comeni-code-site.tar.gz`: `compose.yaml`, `env.example`, `content.tar.gz`, an empty
`tls/` and a `README.md` of one page. `compose.yaml` names our two images and the other two **by fingerprint**, so Docker checks
them. **Two files are the operator's and never in an archive**: `.env`, and `compose.override.yaml`, which Compose reads by itself,
for anything unusual. So unpacking a newer archive over the folder can lose nothing of theirs.

**I2. No script yet.** Every step above is one plain Compose command. A script would only rename them, and grow. Part 9 adds one
where an act takes several steps in order.

**I3. The site's Compose file is its own** (`ops/site/compose.yaml`), beside the development one (gap 2). They differ in nearly
every line that matters: images, passwords, ports, address, restarts. Making one extend the other would put the operator's file in
two pieces. What must stay equal (each service's command, health check and log limit) is compared by a test. Its project is
`comeni-code-site`, so it never shares a volume with a development stack (gap 10).

**I4. A container makes the secrets** (gap 8). `prepare`, our API image, runs first and everything waits for it. In a volume
only our containers mount, it makes what is missing: the secret key, the settings key, and Postgres' and Redis' passwords. Each is
written whole to a new file and then linked to its name, which fails if the name is taken: so a second run, two at once, or one
that was killed, can never change a secret. From those it writes, every time, the files other programs read (the two addresses
with their passwords, Redis' configuration). **If the database is there and its password is not, it stops** and says so, since a new
one would open nothing. A value in `.env` still wins over the file.

`Env` reads the folder named by `CODE_SECRETS_DIR`, through pydantic's own support for files of secrets. Nothing secret is in
`docker inspect` or in the operator's folder, except what they typed there.

**I5. `prepare` also reads the settings**, once, and says in plain words what is wrong with them; today a bad setting is a stack trace
in four containers. Compose itself refuses to begin without the address or `CODE_RUN_BY` (I9).

**I6. A site never opens without content** (gaps 69, 73's first half). After `migrate`, `content` runs `manage.py first_content`: it keeps
the archive's package, asks the address for a newer one, and shows the newest this release can read. The API and the web wait
for it. It succeeds when lessons are shown, though a newer package was refused, and fails when none are. A second run finds
them shown and changes nothing. **A site that writes** (the GitHub App, `CODE_CONTENT_PACKAGES=` blank) may open empty: its lessons
are made there. The health page gains a *content* check with the same rule.

**I7. It comes back after a reboot.** The five services restart unless an operator stopped them; the three that run once do not.
After a reboot Docker starts them in no order, so each must wait or try again by itself. That is tried, not assumed.

**I8. An operator sees one notice** (gap 72), at the top of every Studio page: what needs them, in a sentence, with what to do. An app
adds its own by naming a function in its `AppConfig`, as it names its routes. In this part:
- *Content 8 needs a newer release of Comeni Code. Readers see content 7.*
- *No newer content could be asked for since 3 January.* (after a day of failures)
- *Release 9 is out; this site runs release 7.* with a link to its notes.

Part 8 adds a failed backup. The newest release is asked for once a day by the worker: the highest number published, never GitHub's
*latest* (part 6, L5). Development asks nobody. A notice has no dismiss button: it goes when its reason goes. The same list is for
operators only; others see nothing.

**I9. A privacy page and a data sheet.** `/privacy`, linked from the account menu, sign-up and the password page, says what is
kept, where, for how long, who can see it, and how to take or delete it. It is written from the site's own settings: mail, GitHub
sign-in and a model are mentioned only where they are on. **Who runs the site is `CODE_RUN_BY`**, a line of text the operator must set,
such as `Genomics Lab, University of Porto (lab@example.org)`. The **data sheet** (`docs/reference/data-sheet.md`) is for the institution's own
IT and data protection people: every kind of data, its table, how long it stays, each address the server speaks to and why,
and what a backup holds.

**I10. What we support** (gap 42): the latest release, 64-bit Intel and AMD, Docker Engine 28 or newer with Compose 2.30 or newer, on
Debian 13 or Ubuntu 24.04 and 26.04, with the Postgres and Redis in the file. A database elsewhere is not supported, and the
site's file has no setting for one.

**I11. The release proves it.** `ops/site/pack.py` makes the archive. The release's *build* job takes the newest published content,
packs an archive around the images just built, and installs it with `ops/site/check.sh`; only then are the images pushed. **With no
published content a release stops**, since nobody could install it. CI runs the same check on every pull request, with a package made
from the Salmon fixture.

## Settings in `env.example`

| Setting | |
|---|---|
| `CODE_WEB_ORIGIN` | the address, required |
| `CODE_RUN_BY` | who runs it, required |
| `CODE_TLS` | `auto` as shipped; `files` with `tls/`; blank behind a proxy |
| `CODE_HTTP_PORT`, `CODE_HTTPS_PORT` | `80` and `443`; `127.0.0.1:8090` behind a proxy on the same host |
| `CODE_TRUSTED_PROXY_COUNT` | 1; 2 behind another proxy |
| `CODE_SIGN_UP` | `closed` as shipped |
| `CODE_SMTP_*`, `CODE_EMAIL_FROM`, GitHub sign-in, `CODE_AI_*` | as today, off |

A value with a `$` goes in single quotes, or Compose reads it as a variable. `env.example` says so.

## Done when

- `ops/site/check.sh`, in CI, on a clean machine: unpacks an archive, starts it, makes an operator, adds a learner who sets a password and
  finishes a node, and finds their answers after `down` and `up`.
- A second start, and one after `prepare` was killed, leave every secret as it was. A lost secrets volume beside a database stops.
- With a damaged content package and no address, `up` fails and the web never starts.
- After Docker itself restarts, the site answers and the learner is still signed in.
- An operator sees each notice of this part; an author sees none.
- The privacy page and the data sheet are written; `/privacy` mentions a model only where there is one.

**Waits for the operator:** our own public site, which needs a server, a name and published content (#324), and with it one
certificate from the real authority.

## Rejected

- **An installer that asks questions** (Discourse, Labs): it must be written, tested and kept for two answers.
- **Secrets in `.env`, made by a script:** they would be copied, mailed and committed with it, and an edit could change one.
- **Docker's own `secrets:`** needs files on the host that someone must make first.
- **`curl … | sh`:** nothing here needs to run on the host but Compose.
- **Images as files, or content inside the image:** the first is for offline sites, later; the second would tie each correction of a
  lesson to a release.
- **Mailing notices:** a site may have no mail, and an operator already opens Studio.
