# Data sheet

For an institution's IT and data protection people: what a Comeni Code site keeps, for how long, who can see it, and which
addresses it speaks to. The site's own short version for its readers is at `/privacy`. The institution runs the site and holds
the data; the Comeni project receives none of it.

## What is kept about people

All of it is in the site's Postgres database, in a Docker volume on the server.

| What | When | How long | Who can see it |
|---|---|---|---|
| Email, name, role, a hash of the password (PBKDF2, never the password) | an operator adds someone, or they sign up | until the account is deleted; a sign-up that never proves its address goes after 7 days | the person; operators, but for the hash |
| Their GitHub account: its number, username and name | only if they sign in with GitHub | until the account is deleted | the person |
| That they confirmed being 13 or older, and when | signing up | with the account | the person |
| Who changed their role or access, and when | an operator does it | kept, naming a deleted person no more | the person; operators |
| Their answers, routes and what they marked as known | they learn while signed in | until the account is deleted | **the person only** |
| Sessions | they sign in | 14 days, or until they sign out | nobody |
| What they wrote in Studio: drafts, reviews, requests | they work as an author, reviewer or operator | kept, by a "former member" once the account is deleted | the site's team |
| Which model was used for them, when, and what it cost; never what was said | they use a model in Studio | kept, naming a deleted person no more | operators |
| Their chats with the writing assistant | they use it | until they or their account are deleted | the person only |

Without an account, answers are kept in the visitor's own browser. To build a route the browser says which topics are known, which is neither
kept nor logged. A topic someone asks for is kept, with the goals of the route they were on, and without who asked.

**The web server's log** holds each visit's internet address, the time, the page's path, the answer's code and its size: no search, no known
topic, no link's token. It is limited by size (50 MB for each container), not by days.
Behind a proxy of yours on the same server, it may hold the proxy's address instead; the proxy has a log of its own.

**Limits on requests** count by internet address or account in Redis, in memory, for a day at most.

**Cookies:** `sessionid` (signed in, 14 days) and `csrftoken` (protects forms, set for everyone, one year). There are no analytics, adverts or trackers.

## What a person can do themselves

*Account* downloads one file, with their account, the changes to their access, their answers and their assistant chats. What they wrote in
Studio is not in it: ask an operator. *Account* also deletes the account. Deleting removes the email, name,
sign-in methods, answers and assistant chats at once, and ends every session.

## Addresses the server speaks to

| Address | Why | When |
|---|---|---|
| `github.com`, and the storage it redirects to | newer lessons | daily, where published lessons are shown; not with `CODE_CONTENT_PACKAGES=files` |
| `api.github.com` | whether a newer release is out | daily |
| `acme-v02.api.letsencrypt.org` | the certificate | with `CODE_TLS=auto` |
| where `CODE_BACKUPS` says | backups, encrypted | hourly, when it is an address |
| your mail server | password links and codes | when mail is set up |
| `github.com`, `api.github.com` | signing in with GitHub | when signing in with GitHub is set up |
| `api.github.com` | landing lessons | only where lessons are written |
| `commons.wikimedia.org`, `upload.wikimedia.org` | finding an image, and fetching the one chosen | only where lessons are written |
| the model's provider | see below | only if an operator connects a model |

They learn the server's address, and nothing about its people, but for your mail server, GitHub sign-in and a model. Backups say nothing without the recovery key. `ghcr.io` and `docker.io` are asked for
images when you install or upgrade.

**A model**, where there is one, is sent, without who it came from: the words a visitor types to find a goal; a route's goals and stops, to write the
text between them; a topic someone asks for, to group it with others; and what Studio's team asks it to draft or judge. The provider's own terms then apply.

**A visitor's browser** speaks to the site, to YouTube (its `youtube-nocookie.com` player) on a lesson that has a video, and in Studio
to Wikimedia Commons when choosing an image.

## Where it is, and what protects it

- One server, six containers: web, API, worker, scheduler, Postgres, Redis. Only the web's ports are open.
- HTTPS from the web container, or from a proxy in front of it. Cookies are then marked `Secure`.
- The site makes its own passwords and keys, in a volume only its containers mount.
- **The database is not encrypted on disk.** Use an encrypted disk if your rules ask for one.
- Volumes: `postgres-data` (everything above), `secrets`, `acme` (certificates), `ai-chatgpt` (only if a ChatGPT plan is connected).
- **Backups** hold the database, so everything above but sessions, encrypted before it leaves the server. They go each hour where `CODE_BACKUPS` says, and
  stay 30 days: **a deleted account is gone from them within 31 days**, or later by whatever old versions your storage keeps. Only the recovery key opens them.
- **After a restore**, people who deleted their account since the copy are back. On the same server `./site open` deletes them again by itself. On a new one it cannot
  know: keep a record of the deletions you are asked for, and repeat them before you open the site.
