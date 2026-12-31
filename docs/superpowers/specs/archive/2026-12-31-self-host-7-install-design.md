# Self-hosting part 7: install

Part 7 of #624 (#631). It takes what part 6 releases and makes it a running site. The gaps, by number, are in
[the research](../../../notes/research/2026-12-30-self-hosting.md): 2, 8, 10, 42, 69, 72, 73. Built under the operator's standing
approval of 2026-12-31 ("you can merge plan and build until you finish"); what is decided here is listed for them to read. A fresh
review tried it in throwaways first: four things would have failed on a real server, and the text below is after it.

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
for anything unusual. So a newer archive can lose nothing of theirs. It is still no upgrade: the README says to wait for part 9, since `up` would
migrate the live database with no way back.

**I2. No script yet.** Every step above is one plain Compose command. A script would only rename them, and grow. Part 9 adds one
where an act takes several steps in order.

**I3. The site's Compose file is its own** (`ops/site/compose.yaml`), beside the development one (gap 2). They differ in nearly
every line that matters: images, passwords, ports, address, restarts. Making one extend the other would put the operator's file in
two pieces. What must stay equal (each service's command, health check and log limit) is compared by a test. Its project is
`comeni-code-site`, so it never shares a volume with a development stack (gap 10).

**I4. A container makes the secrets** (gap 8). `prepare`, our API image, runs first and everything waits for it. In a volume
only our containers mount, it makes what is missing: the secret key, the settings key, and Postgres' and Redis' passwords. Each is
written whole to a new file and then given its name, by one run at a time, and one that is there is never written again: so a second
run, two at once, or one that was killed, can never change a secret. From those it writes, every time, the files other programs read (the two addresses
with their passwords, Redis' configuration). A file `database` beside them says which database is live, for part 9 to change. **If
the database is there and its password is not, it stops**, since a new one would open nothing.

- `Env` reads the folder named by `CODE_SECRETS_DIR`, through pydantic's own support for files of secrets.
- **Each has one home.** `prepare` refuses the four typed in `.env`: a key there would outlive a restore that must change it, and
  an address would name another database than the live one.
- Postgres and Redis run as users of their own, so the files are readable by all, in a volume only our containers mount, and only
  `prepare` can write it. It runs as root in its container, as an institution's private key may be closed to anyone else.

**I5. `prepare` also reads the settings**, once, and says in plain words what is wrong with them, the certificate it was promised
included; today a bad setting is a stack trace in four containers. Compose shows only that `prepare` failed, so the README says where
to read why. On a site that runs, Compose has already stopped the old containers when `prepare` refuses, so a change is checked first with
`docker compose run --rm prepare`. Compose itself refuses to begin without the address or `CODE_RUN_BY` (I9).

**I6. A site never opens without content** (gaps 69, 73's first half). After `migrate`, `content` runs `manage.py first_content`: it shows
the archive's package, then asks the address for a newer one and shows the newest this release can read. In that order: only the
newest and the one in use are kept, so an unreadable newer one would push out the archive's. The API and the web wait
for it. It succeeds when lessons are shown, though a newer package was refused, and fails when none are. A second run finds
them shown and changes nothing. **A site that writes** (the GitHub App, `CODE_CONTENT_PACKAGES=` blank) may open empty: its lessons
are made there. The health page gains a *content* check with the same rule.

**I7. It comes back after a reboot.** The five services restart unless an operator stopped them; the three that run once do not.
After a reboot Docker starts them in no order, so each must wait or try again by itself. That is tried, not assumed.

**I8. An operator sees one notice** (gap 72), at the top of every Studio page, with a mark on their account menu everywhere else: what
needs them, in a sentence, with what to do. An app
adds its own by naming a function in its `AppConfig`, as it names its routes. In this part:
- *Content 8 needs a newer release of Comeni Code. Readers see content 7.*
- *No newer content could be asked for since 3 January.* (after a day of failures; the date is in Postgres, since Redis
  forgets at a restart)
- *Release 9 is out; this site runs release 7.* with a link to its notes.

Part 8 adds a failed backup. The newest release is asked for once a day by the worker: the highest number published, never GitHub's
*latest* (part 6, L5). Development asks nobody. A notice has no dismiss button: it goes when its reason goes. The same list is for
operators only; others see nothing.

**I9. A privacy page and a data sheet.** `/privacy`, linked from the account menu, sign-up and the password page, says what is
kept, where, for how long, who can see it, and how to take or delete it. It is written from the site's own settings: GitHub
sign-in and a model are mentioned only where they are on. YouTube is always mentioned: a lesson's player is on the page before anyone
presses play. **Who runs the site is `CODE_RUN_BY`**, a line of text the operator must set,
such as `Genomics Lab, University of Porto (lab@example.org)`. The **data sheet** (`docs/reference/data-sheet.md`) is for the institution's own
IT and data protection people: every kind of data, its table, how long it stays, each address the server speaks to and why,
and what a backup holds.

**I10. What we support** (gap 42): the latest release, 64-bit Intel and AMD, Docker Engine 28 or newer with Compose 2.30 or newer, on
Debian 13 or Ubuntu 24.04 and 26.04, with the Postgres and Redis in the file. A database elsewhere is not supported, and the
site's file has no setting for one.

**I11. The release proves it.** `ops/site/pack.py` makes the archive. It names our images by the registry's fingerprints, which exist
only once they are pushed, so the release has four jobs: *build* (part 6, and it takes the newest published content), *push*, *install*, which
packs the archive and installs it with `ops/site/check.sh`, and *release*, which publishes that same file. **With no published content a
release stops**, since nobody could install it. CI runs the same check on every pull request, with images just built and a package made
from the Salmon fixture.

**I12. Visitors on IPv6 are themselves** (#659). nginx listens on IPv6 where the machine has it, and the site's network has it; else every
such visitor arrives as Docker's own address, and all share one limit.

## Settings in `env.example`

| Setting | |
|---|---|
| `CODE_WEB_ORIGIN` | the address, required |
| `CODE_RUN_BY` | who runs it, required |
| `CODE_TLS` | `auto` as shipped; `files` with `tls/`; blank behind a proxy |
| `CODE_HTTP_PORT`, `CODE_HTTPS_PORT` | `80` and `443`; behind a proxy on the same host `127.0.0.1:8090` and `127.0.0.1:8443`, since it holds 443 |
| `CODE_TRUSTED_PROXY_COUNT` | 1; 2 behind another proxy |
| `CODE_SIGN_UP` | `closed` as shipped |
| `CODE_SMTP_*`, `CODE_EMAIL_FROM`, GitHub sign-in | as today, off. A model is connected in Studio, on the AI page |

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
