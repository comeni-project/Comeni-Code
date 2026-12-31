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
  # The backups are the site's own user's: only a container may remove them.
  docker compose run --rm --no-deps -T --entrypoint find restore \
    /var/lib/code/backups -mindepth 1 -delete >/dev/null 2>&1 || true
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
# First, so that one thing is missing: of two, Compose names either.
sed -i "s|^CODE_RUN_BY=.*|CODE_RUN_BY='O\$Lab, University of Example (lab@example.org)'|" .env
up && fail "it started without an address"
grep -q "Set CODE_WEB_ORIGIN in .env" up.log || fail "it does not say the address is missing: $(cat up.log)"
sed -i -e 's|^CODE_WEB_ORIGIN=.*|CODE_WEB_ORIGIN=https://code.test|' \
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

# ── Backups, and what is said when they fail ────────────────────────────────────────────────────
people() { docker compose exec -T api python - "$1" "${2:--}" <"$walk"; }
key=$(docker compose exec -T worker cat /var/lib/code/secrets/code_recovery_key)
backup() { echo "${key: -4}" | ./site backup >backup.log 2>&1; }
run() { docker compose exec -T worker python apps/api/manage.py shell -c "$1" >run.log 2>&1 || fail "$(cat run.log)"; }
as_root() { docker compose run --rm --no-deps -T --entrypoint sh restore -c "$1"; }

[[ "$(people told "$password")" == *"has no backups"* ]] || fail "nobody is told there are no backups"
echo CODE_BACKUPS=folder >>.env
up || fail "it did not start with backups: $(tail -5 up.log)"
backup && fail "it wrote to a folder it may not write to"
grep -q "chown -R 10001 backups" backup.log || fail "it does not say what to do: $(cat backup.log)"
as_root "chown 10001 /var/lib/code/backups"
backup || fail "no backup: $(cat backup.log)"
told=$(people told "$password") || fail "the operator cannot be asked"
[ -z "$told" ] || fail "a good backup is a notice: $told"
ok "a backup is set up, made and read back"

as_root "cd /var/lib/code/backups && mkdir away && mv config data index keys snapshots away/"
backup && fail "it made a backup though its disk is gone"
grep -q "may not be mounted" backup.log || fail "it does not say the disk is gone: $(cat backup.log)"
grep -qx config <<<"$(as_root "ls /var/lib/code/backups")" && fail "it made a new, empty place for backups"
run "from code_api.backups import _copies
from code_api.backups.models import Backups
from datetime import timedelta
Backups.objects.update(copied_at=Backups.row().copied_at - timedelta(hours=4))
_copies.hourly()"
[[ "$(people told "$password")" == *"No backup was made"*"may not be mounted"* ]] || fail "nobody is told the disk is gone"
as_root "cd /var/lib/code/backups && mv away/* . && rmdir away && cp -a data /var/lib/code/secrets/whole
  find data -type f -size +20k -exec dd if=/dev/zero of={} bs=1024 count=8 seek=8 conv=notrunc \\; 2>/dev/null"
run "from code_api.backups import _copies
from code_api.backups.models import Backups
row = Backups.row(); _copies._read_back(row); row.save()"
[[ "$(people told "$password")" == *"could not be read back"* ]] || fail "nobody is told of a damaged backup"
restore() { printf '1\nrestore\n' | ./site restore >restore.log 2>&1; }
restore && fail "it restored from a damaged backup"
grep -q "Nothing has changed" restore.log || fail "it does not say the site is as it was: $(cat restore.log)"
later || fail "a restore that failed reached the live site"
as_root "cd /var/lib/code/secrets && cp -a whole/. /var/lib/code/backups/data/ && rm -r whole"
backup || fail "no backup once the disk is whole: $(cat backup.log)"
ok "a disk that is gone is said, and a damaged backup never reaches the live site"

# ── A restore on the same server ────────────────────────────────────────────────────────────────
people leaves
beside() { docker compose exec -T postgres psql -U code -d postgres -XAtc "select count(*) from pg_database where datname like 'code\\_%'"; }
(restore || true) &
for _ in $(seq 600); do [ "$(beside)" = 1 ] && break; sleep 0.1; done
[ "$(beside)" = 1 ] || fail "the restore never began"
docker kill "$(docker ps -q --filter "name=${COMPOSE_PROJECT_NAME}-restore-run")" >/dev/null
wait
later || fail "a restore that was killed reached the live site"
restore || fail "no restore: $(cat restore.log)"
[ "$(answers /api/me)" = 503 ] || fail "a restored site answers before it is opened"
[ "$(answers /api/health)" = 200 ] || fail "a closed site is not healthy: $(answers /api/health)"
./site restore --undo >restore.log 2>&1 || fail "no way back: $(cat restore.log)"
later || fail "going back lost Ada's answers or her sign-in"
restore || fail "no second restore: $(cat restore.log)"
printf '\nanother.example\n' | ./site open >open.log 2>&1 && fail "it opened without its address"
grep -q "Deleted again, as they had asked: 1" open.log || fail "it does not say who had left: $(cat open.log)"
[ "$(answers /api/me)" = 503 ] || fail "it opened though its address was wrong"
printf '\ncode.test\n' | ./site open >open.log 2>&1 || fail "it did not open: $(cat open.log)"
later 2>later.log && fail "a sign-in from before the restore still works"
grep -q "Ada is not signed in" later.log || fail "her old sign-in failed otherwise: $(cat later.log)"
people restored
ok "restored, closed, undone, restored, opened: Ada is back, and Bob, who had left, is not"

# ── A new server, from the archive, .env and the recovery key ───────────────────────────────────
backup || fail "no backup after the restore: $(cat backup.log)"
docker compose down -v >/dev/null 2>&1
printf '%s\n1\nrestore\n' "$key" | ./site restore >restore.log 2>&1 || fail "no restore on a new server: $(cat restore.log)"
[ "$(answers /api/me)" = 503 ] || fail "the new server answers before it is opened"
printf '\ncode.test\n' | ./site open >open.log 2>&1 || fail "the new server did not open: $(cat open.log)"
people restored
backup || fail "the new server makes no backups: $(cat backup.log)"
ok "a new server, from the archive, its settings and the recovery key alone"

# ── A database whose secrets are gone ───────────────────────────────────────────────────────────
docker compose down >/dev/null 2>&1
docker volume rm "${COMPOSE_PROJECT_NAME}_secrets" >/dev/null
up && fail "it started with new secrets beside an old database"
logged prepare "its secrets are gone" || fail "prepare does not say the secrets are gone"
ok "a database without its secrets stops, and says so"
