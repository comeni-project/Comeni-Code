# Self-hosting part 1, built: hosting repairs

#625, by its spec and plan. The stack now runs at a real address: alone, behind a proxy in another container, and behind
one on the host. `ops/address/check.sh` runs the real thing at `https://code.test` in CI, in about 90 seconds.

- **One setting is the address**, `CODE_WEB_ORIGIN`. `CODE_ALLOWED_HOSTS`, `CODE_SECURE_COOKIES` and
  `X-Forwarded-Proto` are gone. Off this computer the example key and debug are refused.
- **nginx ends HTTPS itself**, by `CODE_TLS`: `auto`, `files`, or unset behind a proxy. `ops/nginx/servers.sh` writes its
  servers at start and refuses a wrong setting with one sentence.
- A signed-in person is counted as themselves. Mail speaks STARTTLS, TLS or neither. Redis has a password, logs stop at
  50 MB a container, and the worker runs two processes.

**Learned**
- **Renewal works**: a certificate that lives a minute was replaced on its own, and survived a new container with the
  authority gone. Caddy is not needed.
- **LiteLLM downloaded a price list from GitHub at every start**, and with no way out the API's workers sometimes died of a
  deadlock (#640). The dead outbound proxy in the check found it. Prices now come with the pinned version.
- **IPv6 visitors all look like Docker's own address**, so part 7 publishes on IPv4 only.
- Undoing the scheme, the proxy count or the probe each fails the check.

**A developer's `.env`** needs the password in `CODE_REDIS_URL` (`redis://:code@localhost:6380/0`) once Compose's Redis is
recreated; `CODE_ALLOWED_HOSTS` and `CODE_SECURE_COOKIES` do nothing any more.

**Left for part 7:** one certificate from the real authority, at a real address.
