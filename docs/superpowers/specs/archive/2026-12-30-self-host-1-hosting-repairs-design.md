# Self-hosting, part 1: hosting repairs

Part 1 of nine (#625, under #624); the parts list is in the journal entry of 2026-12-30, and gap numbers are
[the research](../../notes/research/2026-12-30-self-hosting.md)'s. **Approved by the operator, 2026-12-30.**

## Why

The stack works at `http://127.0.0.1:8090` and nowhere else. Give it a real address and the API reports itself unhealthy, so the site
never opens. Put a proxy in front and sign-in links lose their `https`. This part makes today's stack run properly at a real address. It adds
no installer: that is part 7.

**Already done, in the two pull requests before this part (#622, #623):** blank settings (H3), the client's address (H4), and logs without queries or
tokens (most of H9). They stay below because this part's tests cover them on a real address.

## Done when

- Under a real address, the scheme, cookies and client address are right in three cases: our nginx alone, behind a proxy on the
  same host, and behind one on another machine or container.
- A certificate issued by a test authority in CI survives a restart, and two supplied certificate files work.
- Two signed-in people behind one address have separate limits.
- Blank settings are unset. The example secret key is refused at any address that is not this computer.
- Mail works on port 465, on 587, and through a plain internal relay.
- Every container is healthy with an outbound proxy set the way Docker documents.
- After a learner opens a route with known topics, no topic's id is in any container's log.

**Non-goals:** a Compose file a lab can use, with HTTPS's ports and volume (7: this repository's own `compose.yaml` stays on this computer, and only
`ops/address/` turns `CODE_TLS` on); the install script and generated secrets (7), one-time links (5), caching rules and old tabs (6), database backups (8).
**Anti-goal:** a second way to say what the address is.

## Decisions

**H1. One address.** `CODE_WEB_ORIGIN` stays, and everything else about the address is worked out from it:

| Was set by hand | Now |
|---|---|
| `CODE_ALLOWED_HOSTS` | the origin's host, plus `localhost` and `127.0.0.1` for development and health checks |
| `CODE_SECURE_COOKIES` | on when the origin is `https` |
| `X-Forwarded-Proto` and `SECURE_PROXY_SSL_HEADER` | gone; allauth's `ACCOUNT_DEFAULT_HTTP_PROTOCOL` is the origin's scheme |

An origin is a scheme, a host and an optional port. Anything more, such as a path, is refused. The two old variables are removed from every file and
ignored if still set. *Cost:* Django no longer thinks a request is HTTPS, so its extra `Referer` check is skipped, and it takes a write whose `Origin` is
the site's own name on plain `http`. The CSRF token still guards every write, and another site's `Origin` is still refused.

**H2. The example key is refused** unless the origin's host is this computer. So is `CODE_DEBUG=true`, which shows settings in error pages.

**H3. Blank means unset, for every setting,** by pydantic-settings' `env_ignore_empty`. `_empty_is_unset` goes. *Cost:* an empty exported variable no longer
overrides a value in `.env`; to switch something off, remove its line.

**H4. One way to find the client.** `rates.client_address` asks allauth, which already reads `CODE_TRUSTED_PROXY_COUNT`: 1 for our nginx alone, 2 with a proxy
in front. A count higher than the proxies there raises an error rather than guessing, so sign-in fails loudly.

**H5. Limits count a signed-in person by account, anyone else by address.** The site-wide limits and every number stay as decided in #595.

**H6. Health checks stay inside their container.** The API's asks with `http.client`, which ignores proxy settings. The web container's checks that its port is open, so neither
a redirect nor a missing certificate can fail it.

**H7. nginx ends HTTPS itself.** `CODE_TLS` says how, and nginx's start-up script writes the matching configuration; the shared locations are one included file.

| `CODE_TLS` | For |
|---|---|
| unset | plain HTTP: this computer, or behind the lab's own proxy |
| `auto` | nginx's own ACME module, already in our image, asks Let's Encrypt; keys are kept in a volume |
| `files` | a certificate and key from the institution, mounted read-only |

With `auto` or `files`, port 80 only redirects and answers the authority. An `https` origin with `CODE_TLS` unset is right behind a proxy, so it starts and logs one line saying so.
**Tried on 2026-12-30** in throwaway containers, with our own web image and Let's Encrypt's test server, Pebble: a certificate in 4 seconds, and after a restart with the
authority switched off, the same one was served from its volume. The module is loaded by one line, so it needs our own `nginx.conf`. CI now sees it renew as well (`ops/address/check.sh`). Not tried: the real authority.

**H8. Mail says how it is protected.** `CODE_SMTP_SECURITY` is `starttls` (the default, as today), `tls` or `none`.

**H9. Logs hold paths, never what follows the `?`.** nginx writes the only access log, without the query, the `Referer` or a link's token (#622). This part adds rotation, at 10 MB and
five files a container.

**H10. Redis has a password,** in the URL the code already reads. This repository's stack uses a fixed one, as it does for Postgres, so the path is always exercised; part 7 generates real ones.

**H11. The worker runs two processes,** instead of one for each processor.

## How it is proved

- **Unit tests:** settings derived from an origin (`http` on this computer, `https` with and without a port, one with a path), the example key, blank values, the client address with one
  and two proxies, and limits for two accounts behind one address.
- **CI, on the running stack:** `ops/stack-check.sh` runs as today, then again under a made-up hostname with a test certificate authority, once more after a restart, and once behind a
  second nginx. An outbound proxy that refuses everything is set throughout.
- **A log test:** `stack-check.sh` opens a route with a known topic, then searches every container's log for its id, alone and behind a proxy.
- **A mail test:** one message really sent to a relay of each kind.
- **By hand, before part 7:** one certificate from the real authority, on a real public address. CI cannot do this.

## Rejected

- **Trusting the scheme from a header.** Each proxy must then be set up right, and a wrong one fails quietly.
- **Trusting a proxy by its address.** Docker hides it when the proxy is on the same host, and every visitor becomes one.
- **Caddy in front of nginx.** A second server to configure, one more proxy to count.
- **Sending known topics in a POST body** to keep them out of logs. The route is a read, and can be cached; cleaning the log also covers the page's own address.
- **Removing the limit on problems.** Counting by account solves the lab's case, and #595 decided the number.
- **Sending `Strict-Transport-Security`.** A lab that must go back to HTTP could not. Its own proxy may send it.

## Risks

- nginx's ACME module is young. CI sees it renew a certificate that lives a minute; the real authority is tried by hand before part 7.
- H1 changes `.env`. The operator's own file needs two lines removed, and `CLAUDE.md`'s settings paragraph is checked in the same change.
- **IPv6 visitors all appear as Docker's own address** (tried 2026-12-30), and would share one limit. Part 7 publishes on IPv4 only.

## For the operator

Nothing here reopens a decision. One thing to know: **H2 means a debug stack can no longer be shown to someone else on your network** at an address that is not this computer.
