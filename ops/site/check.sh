#!/usr/bin/env bash
# Installs a site from its archive, as an institution does, and tries what it promises (self-hosting
# part 7). CI runs it on every change, and a release on the very archive it publishes. It uses its
# own project and volumes, and removes them at the end.
#   ops/site/check.sh ARCHIVE
# SITE_RESTARTS_DOCKER=1 also restarts Docker itself, as a reboot would: only on a machine that runs
# nothing else.
set -euo pipefail
archive=$(realpath "$1")
walk=$(realpath "$(dirname "$0")/walk.py")
umask 077 # an institution's own, sometimes: the site must not depend on it

place=$(mktemp -d)
export COMPOSE_PROJECT_NAME=code-site-check
finish() {
  local status=$?
  if [ "$status" != 0 ]; then
    docker compose ps -a >&2 || true
    docker compose logs --no-color --tail 40 >&2 || true
  fi
  docker compose down -v --remove-orphans >/dev/null 2>&1 || true
  rm -rf "$place"
  exit "$status"
}
fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { echo "ok   $* (${SECONDS}s)"; }
logged() { grep -q "$2" <<<"$(docker compose logs --no-color "$1" 2>&1)"; }
up() { docker compose up -d --wait --wait-timeout 180 >up.log 2>&1; }
# Every secret in one line, without showing it.
secrets() {
  docker compose run --rm --no-deps -T --entrypoint sh prepare \
    -c 'cd /var/lib/code/secrets && sha256sum $(ls -A)' 2>/dev/null | sha256sum
}
answers() { curl -sk -o /dev/null -w '%{http_code}' --connect-to code.test:443:127.0.0.1:18444 "https://code.test$1" || true; }

tar xzf "$archive" -C "$place"
cd "$place/comeni-code-site"
trap finish EXIT
docker compose down -v --remove-orphans >/dev/null 2>&1 || true

# ── What is not filled in, or wrong, is said before anything starts ─────────────────────────────
cp env.example .env
up && fail "it started without an address"
grep -q "Set CODE_WEB_ORIGIN in .env" up.log || fail "it does not say the address is missing: $(cat up.log)"
sed -i -e 's|^CODE_WEB_ORIGIN=.*|CODE_WEB_ORIGIN=https://code.test|' \
  -e "s|^CODE_RUN_BY=.*|CODE_RUN_BY='O\$Lab, University of Example (lab@example.org)'|" \
  -e 's|^CODE_TLS=.*|CODE_TLS=files|' .env
printf 'CODE_HTTP_PORT=127.0.0.1:18090\nCODE_HTTPS_PORT=127.0.0.1:18444\n' >>.env
cat >compose.override.yaml <<'EOF'
services:
  web:
    ports: ["[::1]:18444:443"]
EOF
up && fail "it started without the certificate it was told of"
logged prepare "files needs tls/fullchain.pem" || fail "prepare does not say what is missing"
[ -z "$(docker compose ps -q postgres)" ] || fail "something started before the settings were right"
ok "a missing address and a missing certificate are said, and nothing starts"

openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=code.test \
  -addext subjectAltName=DNS:code.test -keyout tls/privkey.pem -out tls/fullchain.pem 2>/dev/null

# ── Without lessons it does not open ────────────────────────────────────────────────────────────
mv content.tar.gz kept.tar.gz
echo damaged >content.tar.gz
echo 'CODE_CONTENT_PACKAGES=files' >>.env
up && fail "it opened without lessons"
logged content "no lessons to show" || fail "content does not say why"
[ -z "$(docker compose ps -q --status running web)" ] || fail "the web started without lessons"
mv kept.tar.gz content.tar.gz
ok "without lessons the site does not open"

# ── A first start, and what people do ───────────────────────────────────────────────────────────
up || fail "it did not start: $(tail -5 up.log)"
[ "$(answers /)" = 200 ] || fail "the first page answered $(answers /)"
for _ in $(seq 60); do [ "$(answers /api/health)" = 200 ] && break; sleep 1; done
[ "$(answers /api/health)" = 200 ] || fail "it is not healthy: $(answers /api/health)"
ok "it starts, over HTTPS, and is healthy"
if [ -e /proc/net/if_inet6 ]; then
  curl -sk -o /dev/null --connect-to 'code.test:443:[::1]:18444' https://code.test/start || fail "it does not answer on IPv6"
  grep -Eq '[0-9a-f]*:[0-9a-f:]+ \[.*GET /start ' <<<"$(docker compose logs --no-color --no-log-prefix web)" \
    || fail "a visitor on IPv6 is not seen as one"
  ok "a visitor on IPv6 is answered, and seen by their own kind of address"
fi

password=$(openssl rand -hex 12)
docker compose exec -T -e DJANGO_SUPERUSER_EMAIL=op@example.org -e DJANGO_SUPERUSER_PASSWORD="$password" \
  api python apps/api/manage.py createsuperuser --noinput >/dev/null
cookies=$(docker compose exec -T api python - first "$password" <"$walk") || fail "a person could not begin: $cookies"
later() { docker compose exec -T api python - later "$cookies" <"$walk"; }
later || fail "Ada's answers were not found"
ok "an added learner sets a password and finishes a lesson"

seen=$(docker inspect "$(docker compose ps -q postgres)" "$(docker compose ps -q api)" "$(docker compose ps -q redis)")
if grep -qF -- "$(docker compose exec -T postgres cat /run/code/postgres_password)" <<<"$seen"; then
  fail "docker inspect shows the database's password"
fi

# ── Starting again changes nothing ──────────────────────────────────────────────────────────────
before=$(secrets)
up || fail "a second start failed: $(tail -5 up.log)"
docker compose kill -s KILL api worker beat >/dev/null 2>&1
docker compose down >/dev/null 2>&1
up || fail "it did not start again: $(tail -5 up.log)"
[ "$(secrets)" = "$before" ] || fail "a later start changed a secret"
later || fail "Ada's answers or her sign-in were lost by a restart"
ok "started twice, stopped and started: the same secrets, and Ada still signed in"

if [ "${SITE_RESTARTS_DOCKER:-}" = 1 ]; then
  sudo systemctl restart docker
  for _ in $(seq 90); do [ "$(answers /api/health)" = 200 ] && break; sleep 1; done
  [ "$(answers /api/health)" = 200 ] || fail "after Docker restarted: $(answers /api/health)"
  later || fail "Ada's answers or her sign-in were lost by Docker's restart"
  ok "it came back by itself after Docker restarted"
fi

# ── A database whose secrets are gone ───────────────────────────────────────────────────────────
docker compose down >/dev/null 2>&1
docker volume rm "${COMPOSE_PROJECT_NAME}_secrets" >/dev/null
up && fail "it started with new secrets beside an old database"
logged prepare "its secrets are gone" || fail "prepare does not say the secrets are gone"
ok "a database without its secrets stops, and says so"
