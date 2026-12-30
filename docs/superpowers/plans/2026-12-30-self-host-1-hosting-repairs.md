# Hosting repairs: implementation plan

> **For agentic workers:** use superpowers:executing-plans, task by task. Test first; watch each test fail.

**Goal:** the stack runs properly at a real address, on HTTPS, alone or behind a proxy.

**Architecture:** `Env` works everything about the address out of `CODE_WEB_ORIGIN`. nginx's start-up script writes its server blocks from the same
variable and `CODE_TLS`; the locations stay one committed file. A Compose overlay under `ops/address/` runs the real stack at `code.test` in CI.

**Tech stack:** Django 6.1, allauth 65.19, pydantic-settings, nginx 1.31 with its ACME module, Compose, Pebble (Let's Encrypt's test server).

**Spec:** [hosting repairs](../specs/2026-12-30-self-host-1-hosting-repairs-design.md) (H1–H11). Issue #625. **Execution:** native, on the operator's word.

## Global constraints

- The address is said once. No file sets `CODE_ALLOWED_HOSTS` or `CODE_SECURE_COOKIES`, and nothing reads `X-Forwarded-Proto`.
- `CODE_TLS` is unset, `auto` or `files`. `CODE_SMTP_SECURITY` is `starttls` (default), `tls` or `none`.
- *This computer* means the host is `localhost`, `127.0.0.1` or `::1`.
- The limits' numbers do not change (#595). Every image is pinned by digest.
- Logs: 10 MB, five files a container. The worker runs two processes.

## Review focus

1. `CODE_TLS` with an `http` origin: refused at start with a sentence, never a site that half works. (Task 5)
2. An origin with a port, `https://lab.example:8443`: the redirect goes there, and `Host` still passes. (Tasks 1, 5)
3. `files` with no certificate mounted: nginx says which file is missing and stops. (Task 5)
4. An origin written `https://Lab.Example`: the same as lower case, as browsers send it. (Task 1)
5. A signed-in person and a signed-out one at one address: neither spends the other's limit. (Task 2)

---

### Task 1: One address (H1, H2)

**Files:** `apps/api/src/code_api/config/env.py`, `settings.py`; `compose.yaml`, `.env.example`, `.github/workflows/ci.yml`, `ops/nginx/default.conf`;
tests `apps/api/tests/test_env.py`, `test_access.py`, `tests/repo/test_proxies.py`.

**Produces:** `Env.web_host -> str`, `Env.https -> bool`, `Env.allowed_hosts -> list[str]` (properties); `EXAMPLE_KEY: str` in `env.py`.

- [ ] Failing tests: `https://lab.example:8443` gives hosts `["lab.example", "localhost", "127.0.0.1"]` and `https` true; `http://127.0.0.1:8090` gives false;
  `https://Lab.Example/` equals `https://lab.example`; refused: `lab.example`, `ftp://lab.example`, `https://lab.example/code`, `https://a@lab.example`, `https://lab.example?x`,
  a port that is not a number; the example key and `CODE_DEBUG=true` each refused at `https://lab.example` and taken at the three local hosts;
  `EXAMPLE_KEY` is the one in `.env.example`; the two old variables are ignored; `ACCOUNT_DEFAULT_HTTP_PROTOCOL` follows the origin and
  `SECURE_PROXY_SSL_HEADER` is not set; `X-Forwarded-Proto` is in no nginx file.
- [ ] Implement; remove the old variables from every file; run; commit `feat(api): one setting holds the address (#625)`.

### Task 2: Limits count a person (H5)

**Files:** `apps/api/src/code_api/rates.py`; `apps/api/tests/test_anonymous_bounds.py`.

- [ ] Failing test: two members at one address each get 120 calls to a problem route and are refused on the 121st, and a signed-out caller there still gets through.
- [ ] `allowed` counts by `public_id` when `request.user` is signed in, else by address, each hashed as today; the site-wide bound is unchanged. Commit.

### Task 3: Mail says how it is protected (H8)

**Files:** `env.py`, `config/auth.py`, `.env.example`; `test_allauth.py`, `test_env.py`.

- [ ] Failing test over the three values: `starttls` → `use_tls` true; `tls` → `use_ssl` true; `none` → neither; any other value refused.
- [ ] `Env.smtp_security: Literal["starttls", "tls", "none"] = "starttls"`; `mailers` passes both options. Commit.

### Task 4: The containers (H6, H9–H11)

**Files:** `apps/api/src/code_api/health/probe.py`, `compose.yaml`, `.env.example`; `apps/api/tests/test_probe.py`, new `tests/repo/test_compose.py`.

- [ ] Failing tests: with `http_proxy` naming a dead address the probe still answers 200; every service in `compose.yaml` has the `json-file` driver with
  `max-size: 10m`, `max-file: "5"`; Redis has `--requirepass`, and both Redis URLs carry its password; the worker has `--concurrency 2`; web's check is `nc -z 127.0.0.1 80`.
- [ ] Probe with `http.client`, keeping `status(url, timeout)` and `main(url)`. Redis's own check reads `REDISCLI_AUTH`. Commit.

### Task 5: nginx ends HTTPS (H7)

**Files:** create `ops/nginx/nginx.conf` (loads the ACME module; the `map`, `log_format` and `resolver`), `ops/nginx/app.conf` (today's locations and headers, unchanged),
`ops/nginx/servers.sh` (installed as `/docker-entrypoint.d/40-code-servers.sh`); delete `ops/nginx/default.conf`; `apps/web/Dockerfile`, `compose.yaml`; tests
`tests/repo/test_proxies.py`, `test_csp.py`, new `tests/repo/test_servers.py`.

**Interface:** `servers.sh` reads `CODE_WEB_ORIGIN` (default `http://localhost`), `CODE_TLS`, `CODE_ACME_DIRECTORY` (default Let's Encrypt's) and `CODE_ACME_CA` (default the system's),
and writes `${CODE_NGINX_OUT:-/etc/nginx/conf.d}/default.conf`. Certificates: `/etc/nginx/tls/fullchain.pem` and `privkey.pem`. ACME state: `/var/lib/acme`.

- [ ] Failing tests, running the script with `sh`: unset → one server on 80 that includes `app.conf`; `auto` → 80 redirects to the origin, 443 names the host and `acme_certificate`;
  `files` → 443 names the two files; `auto` at an `http` origin, an unknown value and a missing file each exit non-zero with one sentence; an `https` origin with it unset says one line and starts.
- [ ] Implement; `nginx -t` in the built image for all three. Commit.

### Task 6: The stack at a real address, in CI

**Files:** create `ops/address/compose.yaml` (the overlay: `code.test`, Pebble, two clients, an outer nginx, a dead outbound proxy on every service), `ops/address/outer.conf`,
`ops/address/pebble.json`, `ops/address/check.sh`; `ops/stack-check.sh`; `.github/workflows/ci.yml` (inside the `stack` job, so no required check is renamed).

- [ ] `check.sh`, under its own Compose project name so it never touches the development stack, checks in turn:
  1. `auto`: a certificate for `code.test`; port 80 redirects; the CSRF cookie is `Secure`; GitHub's redirect address starts `https://code.test`; one client's 121st problem call is 429 while the other's first is not,
     and a forged `X-Forwarded-For` does not help the first.
  2. Restarted with Pebble stopped: the same serial number.
  3. A certificate that lives a minute is renewed: a new serial number. **If this fails, stop: Caddy goes to the operator.**
  4. `files`: the supplied certificate is served.
  5. Behind the outer nginx, in a container and on the host's network, with a proxy count of 2: the cookie, redirect and limit checks again.
  6. No container's log holds a known topic.
- [ ] Watch it fail with each fix undone in turn (scheme, count, probe). Commit.
- [ ] By hand, once: how an IPv6 visitor's address arrives. Record it for part 7.

### Task 7: Close

- [ ] `CLAUDE.md` (settings paragraph, layout), `.env.example`, a journal entry; every suite; a fresh reviewer reads the branch; its findings fixed; the pull request.
- [ ] Left for part 7: one certificate from the real authority, on a real address.
