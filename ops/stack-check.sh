#!/usr/bin/env bash
# Checks a running Compose stack through the web service, as a browser would (M0 part 8 spec,
# P8.3). Run after `docker compose up -d --wait`; CI runs exactly this.
set -euo pipefail

BASE="${CODE_STACK_URL:-http://127.0.0.1:8090}"
# How to reach it, when its name is not this machine's to look up (ops/address/check.sh).
read -ra REACH <<<"${CODE_STACK_CURL:-}"
curl() { command curl "${REACH[@]}" "$@"; }
HEALTH_WAIT_S="${CODE_STACK_HEALTH_WAIT_S:-60}"

fail() {
  echo "FAIL: $*" >&2
  docker compose ps >&2 || true
  docker compose logs --no-color --tail 80 >&2 || true
  exit 1
}

# The worker check reads down until the first heartbeat (part 4), so wait for 200.
status=""
for _ in $(seq 1 "$HEALTH_WAIT_S"); do
  status=$(curl -s -o /tmp/code-stack-health.json -w '%{http_code}' "$BASE/api/health" || true)
  [ "$status" = "200" ] && break
  sleep 1
done
[ "$status" = "200" ] || fail "/api/health answered ${status:-nothing} after ${HEALTH_WAIT_S}s: $(cat /tmp/code-stack-health.json 2>/dev/null)"
echo "ok   /api/health 200: $(cat /tmp/code-stack-health.json)"

# Deep paths are the app's own routes: nginx must serve index.html for them too (M3P6.4).
for path in / /health /identity "/route?goal=salmon" /node/dna-and-genes; do
  curl -sf "$BASE$path" | grep '<div id="root">' >/dev/null || fail "$path is not the app's index.html"
  echo "ok   $path serves the app"
done

# The app's Content Security Policy (#365): on the app's paths, never on the API's.
policy=$(curl -s -D - -o /dev/null "$BASE/" | tr -d '\r' | grep -i '^content-security-policy:' || true)
case "$policy" in
  *"script-src 'self';"*) echo "ok   / sends the Content Security Policy" ;;
  *) fail "/ sends no Content Security Policy with script-src 'self': ${policy:-none}" ;;
esac
if curl -s -D - -o /dev/null "$BASE/api/health" | grep -i '^content-security-policy:' >/dev/null; then
  fail "/api/health sends the app's Content Security Policy"
fi
echo "ok   /api/health sends none"

# What the browser receives, and under which licences (self-hosting part 6, L8).
curl -sf "$BASE/licenses.txt" | grep '^@fontsource-variable/lexend ' >/dev/null || fail "/licenses.txt does not name the fonts"
echo "ok   /licenses.txt names what the app is sent with"

docs=$(curl -sf "$BASE/api/docs") || fail "/api/docs did not answer 200"
asset=$(printf '%s' "$docs" | grep -o '/static/[^"]*' | head -n 1)
[ -n "$asset" ] || fail "/api/docs names no /static/ file"
curl -sf -o /dev/null "$BASE$asset" || fail "$asset did not load"
echo "ok   /api/docs 200 and $asset loads"

# An image upload of 2 MB passes nginx (#353): Django answers it (401 signed out), never nginx's 413.
blob=$(mktemp)
head -c 2200000 /dev/zero > "$blob"
status=$(curl -s -o /dev/null -w '%{http_code}' -X POST -F "upload=@$blob" \
  "$BASE/api/studio/drafts/00000000-0000-0000-0000-000000000000/images" || true)
rm -f "$blob"
[ "$status" != "413" ] || fail "a 2 MB upload was refused by nginx (413)"
echo "ok   a 2 MB upload reaches the API ($status)"

# No log says what a learner knows, or holds a link's token: neither the request's own address, nor
# the page's, sent as the Referer.
curl -s -o /dev/null -H "Referer: $BASE/route?goal=salmon&known=logged-referer" \
  "$BASE/api/routes?goal=salmon&known=logged-topic&forgotten=logged-gone" || true
curl -s -o /dev/null "$BASE/verify-email/logged-token" || true
logs=$(docker compose logs --no-color)
grep -q 'GET /api/routes ' <<<"$logs" || fail "the access log has no line for /api/routes"
if grep -E 'logged-(topic|gone|referer|token)' <<<"$logs" >&2; then
  fail "a log holds what a learner knows, or a token"
fi
echo "ok   no log holds a known topic or a token"

# The page is asked for every time, its hashed files are kept, and a missing one is a 404 (#617).
curl -s -D - -o /dev/null "$BASE/route" | grep -i '^cache-control: no-cache' >/dev/null || fail "/route may be cached"
script=$(curl -sf "$BASE/" | grep -o '/assets/[^"]*\.js' | head -n 1)
[ -n "$script" ] || fail "/ names no script"
curl -s -D - -o /dev/null "$BASE$script" | grep -i '^cache-control: .*immutable' >/dev/null || fail "$script is not kept"
status=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/assets/gone-00000000.js" || true)
[ "$status" = "404" ] || fail "a missing script answered $status, not 404"
echo "ok   the page is never stale, and a missing script is a 404"
