#!/usr/bin/env bash
# The stack at a real address (self-hosting part 1): HTTPS from a certificate authority, HTTPS from
# given files, and behind a lab's own proxy. CI runs exactly this. It uses its own project and
# volumes, never the development stack's, and removes them at the end.
set -euo pipefail
cd "$(dirname "$0")/../.."

ADDRESS_GIVEN=$(mktemp -d)
export ADDRESS_GIVEN ADDRESS_TLS="" ADDRESS_PROXIES=1
# `-p`, since a shell's COMPOSE_PROJECT_NAME would win over the file's name, and this ends in `down -v`.
stack() { docker compose -p code-address --env-file /dev/null -f compose.yaml -f ops/address/compose.yaml "$@"; }
CORE=(postgres redis migrate api worker beat web)

finish() {
  local status=$?
  if [ "$status" != 0 ]; then
    stack ps -a >&2 || true
    stack logs --no-color --tail 60 >&2 || true
  fi
  stack --profile '*' down -v --remove-orphans >/dev/null 2>&1 || true
  rm -rf "$ADDRESS_GIVEN"
  exit "$status"
}
trap finish EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
# A Compose command, silent unless it fails.
quiet() { local said; said=$(stack "$@" 2>&1) || fail "docker compose $*: $said"; }
ok() { echo "ok   $* (${SECONDS}s)"; }

# ── How each visitor asks: by the site's name, at whatever stands in front ─────────────────────
# `inside <visitor> <host:port>` from a container; `outside <address>` from this machine.
inside() { ask=(stack exec -T "$1" curl -sk --connect-to "code.test:443:$2"); }
outside() { ask=(curl -sk --interface "$1" --connect-to code.test:443:127.0.0.1:18443); }

serial() {
  stack exec -T ada curl -sk -o /dev/null -w '%{certs}' --connect-to code.test:443:web:443 \
    https://code.test/ | sed -n 's/^Serial Number://p' | head -n 1
}

# Everything ops/stack-check.sh asks of a stack, its search of every container's log included, asked
# of https://code.test at a port of this machine.
whole_site() {
  local said
  said=$(COMPOSE_PROJECT_NAME=code-address COMPOSE_FILE=compose.yaml:ops/address/compose.yaml \
    COMPOSE_ENV_FILES=/dev/null CODE_STACK_URL=https://code.test \
    CODE_STACK_CURL="-k --connect-to code.test:443:127.0.0.1:$2" ops/stack-check.sh 2>&1) \
    || fail "$1: $said"
  ok "$1: all of stack-check.sh"
}

# The scheme, the cookies and the visitor's address, as the API sees them: `visitor_a` and
# `visitor_b` set `ask` to two people with different addresses.
right_address() {
  local where=$1 headers token back codes
  stack exec -T redis redis-cli flushall >/dev/null
  visitor_a
  headers=$("${ask[@]}" -D - -o /dev/null https://code.test/api/me | tr -d '\r')
  token=$(printf '%s\n' "$headers" | sed -n 's/^[Ss]et-[Cc]ookie: csrftoken=\([^;]*\);.*Secure.*/\1/p')
  [ -n "$token" ] || fail "$where: the CSRF cookie is not Secure: $headers"
  back=$("${ask[@]}" -D - -o /dev/null -X POST -H 'Origin: https://code.test' \
    -H "Cookie: csrftoken=$token" -d "csrfmiddlewaretoken=$token&provider=github&process=login" \
    --data-urlencode callback_url=https://code.test/ \
    https://code.test/_allauth/browser/v1/auth/provider/redirect | tr -d '\r')
  printf '%s' "$back" | grep -qi '^location: https://github.com/.*redirect_uri=https%3A%2F%2Fcode.test%2F' \
    || fail "$where: GitHub would not send people back to https://code.test: $back"
  # The limit is counted by the clock's hour, so none of this may cross one.
  while [ $((3600 - $(date +%s) % 3600)) -lt 30 ]; do sleep 1; done
  # 503 is the API's own answer here: this stack holds no content.
  codes=$("${ask[@]}" -o /dev/null -w '%{http_code}\n' "$PROBLEM&n=[1-120]" | sort | uniq -c | xargs)
  [ "$codes" = "120 503" ] || fail "$where: within the limit, the answers were: $codes"
  # A made-up address in the header changes nothing: only what our proxies saw counts.
  codes=$("${ask[@]}" -o /dev/null -w '%{http_code}' -H 'X-Forwarded-For: 203.0.113.9' "$PROBLEM&n=121")
  [ "$codes" = 429 ] || fail "$where: the 121st call answered $codes, not 429"
  visitor_b
  codes=$("${ask[@]}" -o /dev/null -w '%{http_code}' "$PROBLEM&n=1")
  [ "$codes" = 503 ] || fail "$where: a second visitor's first call answered $codes, not 503"
  ok "$where: https links, Secure cookies, and a limit for each visitor"
}
PROBLEM='https://code.test/api/nodes/nope/problem/dataset?seed=1&version=v'

# ── What the stack is given ────────────────────────────────────────────────────────────────────
chmod 755 "$ADDRESS_GIVEN"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=code.test -set_serial 0x5e1f \
  -keyout "$ADDRESS_GIVEN/privkey.pem" -out "$ADDRESS_GIVEN/fullchain.pem" 2>/dev/null
chmod 644 "$ADDRESS_GIVEN/privkey.pem"
quiet create --quiet-pull pebble
quiet cp pebble:/test/certs/pebble.minica.pem "$ADDRESS_GIVEN/pebble.pem"
quiet build migrate web

# ── 1. nginx gets its own certificate ──────────────────────────────────────────────────────────
export ADDRESS_TLS=auto
quiet up -d --wait --wait-timeout 180 --quiet-pull pebble "${CORE[@]}" ada ben
ok "every container is healthy with an outbound proxy set"
first=""
for _ in $(seq 60); do first=$(serial || true); [ -n "$first" ] && break; sleep 1; done
[ -n "$first" ] || fail "no certificate after a minute"
ok "the authority gave a certificate: $first"
moved=$(stack exec -T ada curl -s -o /dev/null -w '%{http_code} %{redirect_url}' 'http://code.test/route?goal=salmon')
[ "$moved" = "301 https://code.test/route?goal=salmon" ] || fail "port 80 answered $moved"
ok "port 80 sends people to https"
visitor_a() { inside ada web:443; }
visitor_b() { inside ben web:443; }
right_address "nginx alone"
whole_site "nginx alone" 18444

second=$first
for _ in $(seq 90); do second=$(serial || true); [ -n "$second" ] && [ "$second" != "$first" ] && break; sleep 1; done
[ -n "$second" ] && [ "$second" != "$first" ] || fail "a certificate that lives a minute was not renewed"
ok "it was renewed: $second"
quiet stop pebble
quiet up -d --wait --force-recreate --no-deps web
[ "$(serial)" = "$second" ] || fail "after a restart the certificate is $(serial), not $second"
ok "a new container, with the authority gone, serves the same certificate"

# ── 2. The institution's own certificate ───────────────────────────────────────────────────────
export ADDRESS_TLS=files
quiet up -d --wait --no-deps web
[ "$(serial)" = 5e1f ] || fail "the given certificate is not the one served: $(serial)"
ok "given files are served"

# ── 3. Behind a lab's own proxy ────────────────────────────────────────────────────────────────
export ADDRESS_TLS="" ADDRESS_PROXIES=2
quiet up -d --wait --no-deps api web
quiet up -d --wait --no-deps outer outer-host # each looks its site up once, as it starts
visitor_a() { inside ada outer:443; }
visitor_b() { inside ben outer:443; }
right_address "behind a proxy in another container"
visitor_a() { outside 127.0.0.1; }
visitor_b() { outside 127.0.0.2; }
right_address "behind a proxy on this host"
whole_site "behind a proxy on this host" 18443
