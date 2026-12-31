#!/usr/bin/env bash
# Upgrades a site and makes it fail in every way we know (self-hosting part 9, U12). After each, Ada
# finishes one lesson more on the old release; the upgrade that succeeds must hold them all.
#   ops/site/upgrade.sh OLD [NEW]
# OLD and NEW are archives; NEW is OLD's own when it is left out. What is tried is always NEW under
# the next number, with a migration planted, a service more and a service less than OLD.
# The database is in memory, 3 GB, so that a full disk is real and small.
set -euo pipefail
old=$(realpath "$1")
new=$(realpath "${2:-$1}")
walk=$(realpath "$(dirname "$0")/walk.py")
place=$(mktemp -d)
export COMPOSE_PROJECT_NAME=code-upgrade-check
holder=code-upgrade-holder
clean() {
  docker rm -f comeni-code-upgrade "$holder" >/dev/null 2>&1 || true
  docker compose down -v --remove-orphans >/dev/null 2>&1 || true
}
finish() {
  local status=$?
  if [ "$status" != 0 ]; then
    docker compose ps -a >&2 || true
    docker compose logs --no-color --tail 40 >&2 || true
  fi
  docker compose run --rm --no-deps -T --entrypoint find restore \
    /var/lib/code/backups -mindepth 1 -delete >/dev/null 2>&1 || true # they are the site's own user's
  clean
  docker image rm code-upgrade-old code-upgrade-new code-upgrade-{broken,slow,filler,empty} >/dev/null 2>&1 || true
  rm -rf "$place"
  exit "$status"
}
fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { echo "ok   $* (${SECONDS}s)"; }
image() { tar xzOf "$1" comeni-code-site/compose.yaml | sed -n 's/^  image: //p' | head -1; }
number() { docker run --rm --entrypoint printenv "$1" CODE_RELEASE; }

mkdir "$place/old" && tar xzf "$old" -C "$place/old"
cd "$place/old/comeni-code-site"
trap finish EXIT
clean # of a run that was killed

# ── What no release may change by itself (U11) ───────────────────────────────────────────────────
fixed() { # the project's name, its volumes, and Postgres' major version, which cannot read another's files
  local text
  text=$(tar xzOf "$1" comeni-code-site/compose.yaml)
  grep '^name:' <<<"$text"
  grep -o 'image: postgres:[0-9]*' <<<"$text"
  sed -n '/^volumes:/,$p' <<<"$text"
}
[ "$(fixed "$old")" = "$(fixed "$new")" ] || fail "the new release changes what must stay: $(diff <(fixed "$old") <(fixed "$new"))"

# ── The two releases ────────────────────────────────────────────────────────────────────────────
before=$(number "$(image "$old")")
after=$((before + 1))
docker tag "$(image "$old")" code-upgrade-old
migration() { # NAME SQL: the new release's image, with that migration last
  docker build -q -t "code-upgrade-$1" - >/dev/null <<EOF
FROM $(image "$new")
USER root
ENV CODE_RELEASE=$after
RUN last=\$(ls /app/apps/api/src/code_api/backups/migrations | grep '^0' | tail -1 | sed 's/.py//') && printf '%s\n' \
  'from django.db import migrations' \
  'class Migration(migrations.Migration):' \
  "    dependencies = [('backups', '\$last')]" \
  '    operations = [migrations.RunSQL("""$2""")]' \
  > /app/apps/api/src/code_api/backups/migrations/9999_planted.py
USER code
EOF
}
migration new "CREATE TABLE planted (id int)"
migration broken "SELECT 1/0"
migration slow "SELECT pg_sleep(20)"
migration filler "CREATE TABLE filler AS SELECT g, repeat(md5(g::text), 30) || g AS v FROM generate_series(1, 9000000) g"
migration empty "TRUNCATE content_indexbuild, content_contentpackage CASCADE"

service() { # one that only this release has
  printf '  %s:\n    image: %s\n    entrypoint: ["sleep", "infinity"]\n    init: true\n\n' "$1" "$2"
}
sed -i "s|^networks:|$(service only-old code-upgrade-old | sed 's/$/\\n/' | tr -d '\n')networks:|" compose.yaml

# An archive of the new release: IMAGE, then what to change in it, as `sed` expressions for a file.
archive() {
  local with=$1; shift
  rm -rf "$place/made" && mkdir "$place/made" && tar xzf "$new" -C "$place/made"
  (
    cd "$place/made/comeni-code-site"
    sed -i -e "s|image: $(image "$new")\$|image: code-upgrade-$with|" \
      -e "s|^networks:|$(service only-new code-upgrade-new | sed 's/$/\\n/' | tr -d '\n')networks:|" compose.yaml
    while [ $# -gt 0 ]; do
      cp "$1" "$1.as-it-was"
      sed -i "$2" "$1"
      ! cmp -s "$1" "$1.as-it-was" || { echo "nothing to change in $1: $2" >&2; exit 1; }
      rm "$1.as-it-was"
      shift 2
    done
  )
  tar czf "$place/new.tar.gz" -C "$place/made" comeni-code-site
}
upgrade() { ./site upgrade "$place/new.tar.gz" >"$place/log" 2>&1; }

# ── The old site ────────────────────────────────────────────────────────────────────────────────
sed -e 's|^CODE_WEB_ORIGIN=.*|CODE_WEB_ORIGIN=https://code.test|' -e "s|^CODE_RUN_BY=.*|CODE_RUN_BY='A lab'|" \
  -e 's|^CODE_TLS=.*|CODE_TLS=files|' env.example >.env
rm env.example README.md # as people do
printf 'CODE_HTTP_PORT=127.0.0.1:18091\nCODE_HTTPS_PORT=127.0.0.1:18445\nCODE_CONTENT_PACKAGES=files\nCODE_BACKUPS=folder\n' >>.env
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=code.test \
  -addext subjectAltName=DNS:code.test -keyout tls/privkey.pem -out tls/fullchain.pem 2>/dev/null
cat >compose.override.yaml <<'EOF'
volumes:
  postgres-data:
    driver_opts: {type: tmpfs, device: tmpfs, o: size=3g}
EOF
docker compose create >/dev/null 2>&1
# What is in memory lasts while something holds it.
docker run -d --init --name "$holder" -v "${COMPOSE_PROJECT_NAME}_postgres-data:/held" --entrypoint sleep code-upgrade-old infinity >/dev/null
docker compose up -d --wait --wait-timeout 180 >"$place/log" 2>&1 || fail "the old site did not start: $(tail -5 "$place/log")"
docker compose exec -T -e DJANGO_SUPERUSER_EMAIL=op@example.org -e DJANGO_SUPERUSER_PASSWORD=an-operator-of-the-check \
  api python apps/api/manage.py createsuperuser --noinput >/dev/null
cookies=$(docker compose exec -T api python - first an-operator-of-the-check <"$walk") || fail "a person could not begin: $cookies"
finished=1
as_root() { docker compose run --rm --no-deps -T --entrypoint sh restore -c "$1"; }
key=$(docker compose exec -T worker cat /var/lib/code/secrets/code_recovery_key)
as_root "chown 10001 /var/lib/code/backups"
echo "${key: -4}" | ./site backup >"$place/log" 2>&1 || fail "no backup: $(cat "$place/log")"

runs() { docker compose exec -T api printenv CODE_RELEASE; }
query() { docker compose exec -T postgres psql -U code -d postgres -XAtc "$1"; }
# The old release answers, holds everything, takes more, and nothing of the attempt is left.
whole() {
  [ "$(runs)" = "$before" ] || fail "$1: release $(runs) runs"
  docker compose exec -T api python - more "$cookies" "$finished" <"$walk" || fail "$1: the old site is not whole"
  finished=$((finished + 1))
  [ -n "$(docker compose ps -q --status running only-old)" ] || fail "$1: a service of the old release is gone"
  [ -z "$(docker ps -q --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME" --filter label=com.docker.compose.service=only-new)" ] \
    || fail "$1: a service of the new release still runs"
  [ ! -d before ] || fail "$1: before/ is still there"
  [ "$(query "select count(*) from pg_database where datname like 'code%'")" = 1 ] || fail "$1: a copy is left"
}
refused() { # SAID WHAT: the upgrade fails, says that, and the old site is whole
  if upgrade; then fail "$2: the upgrade went on"; fi
  grep -q "$1" "$place/log" || fail "$2: it does not say why: $(tail -30 "$place/log")"
  whole "$2"
  ok "$2"
}
ok "release $before runs, and Ada finished a lesson"

# ── Refused while the site runs ─────────────────────────────────────────────────────────────────
started=$(docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q api)")
# shellcheck disable=SC2016 # for Compose to read
archive new compose.yaml 's|    CODE_DEBUG: "false"|&\n    CODE_NEW: ${CODE_NEW:?Set CODE_NEW in .env}|'
refused "Set CODE_NEW in .env" "a setting the new release needs"
as_root "head -c 1200M /dev/zero > /var/lib/code/database/something-else"
archive new
refused "GB free, and this needs" "no room for a second database"
as_root "rm /var/lib/code/database/something-else"
cp "$old" "$place/new.tar.gz"
upgrade || fail "the release it runs is an error: $(cat "$place/log")"
grep -q "This site runs release $before" "$place/log" || fail "it does not say so: $(cat "$place/log")"
[ "$(docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q api)")" = "$started" ] || fail "the site was stopped for nothing"

# ── Failures after it stopped ───────────────────────────────────────────────────────────────────
archive broken
refused "division by zero" "a migration that fails"
archive empty content.tar.gz '1s/^/damaged/'
refused "no lessons to show" "no lessons the new release can read"
archive filler
refused "No space left on device" "a disk that fills during the migration"
archive new compose.yaml 's|^  api:$|&\n    command: ["false"]|'
refused "The old release runs again" "an API that does not start"

# While the new release waits, it serves nobody: what it would take could be thrown away.
archive new compose.yaml 's|"beat", "-l", "info".*|"beat", "--no-such-option"]|'
while [ ! -f "$place/enough" ]; do
  curl -sk -o /dev/null -m 5 -w '%{http_code} %header{comeni-code-release}\n' \
    --connect-to code.test:443:127.0.0.1:18445 https://code.test/api/me || true
  sleep 0.3
done >"$place/seen" &
refused "not well" "a beat that dies"
touch "$place/enough" && wait
grep -qx "503 $after" "$place/seen" || fail "the new release was never seen waiting: $(sort "$place/seen" | uniq -c)"
if grep -Eq "^[^5].* $after\$" "$place/seen"; then fail "the new release served someone before it was confirmed"; fi
ok "a release that waits serves nobody"

# ── The script is stopped, or nobody reads what it says ─────────────────────────────────────────
copies() { # until the new release is at work on its copy
  for _ in $(seq 600); do
    [ "$(query "select count(*) from pg_database where datname like 'code\\_%'")" = 1 ] && return
    sleep 0.2
  done
  return 1
}
archive slow
upgrade &
copies || fail "no copy was begun: $(cat "$place/log")"
pkill -TERM -f "sh new/site upgrade-here"
if wait $!; then fail "a script that was stopped went on"; fi
whole "stopped while copying"
ok "stopped while copying"
archive broken
stopped=$(docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q api)")
./site upgrade "$place/new.tar.gz" 2>&1 | sed -n "/api-1 *Stopped/q" || true
[ "$(docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q api)")" != "$stopped" ] || fail "nobody reads: the site was never stopped"
whole "nobody reads what it says"
ok "nobody reads what it says"

# ── The script is killed ────────────────────────────────────────────────────────────────────────
# In step 3, with its container left at work: the old site starts, is used, and the copy must not count.
archive slow
upgrade &
copies || fail "no copy was begun: $(cat "$place/log")"
./site upgrade "$place/new.tar.gz" >"$place/second" 2>&1 && fail "two upgrades ran at once"
grep -q "Another ./site is at work" "$place/second" || fail "the second does not say why: $(cat "$place/second")"
pkill -9 -f "sh new/site upgrade-here" || fail "there was no script to kill"
wait || true
[ -n "$(docker ps -q --filter name=^comeni-code-upgrade$)" ] || fail "the container was not left at work"
docker compose up -d --wait >"$place/log" 2>&1 || fail "the old site does not start beside a copy at work: $(cat "$place/log")"
docker compose exec -T api python - more "$cookies" "$finished" <"$walk" || fail "killed in step 3"
finished=$((finished + 1))
docker wait comeni-code-upgrade >/dev/null 2>&1 || true
archive broken # begins again, and fails: what is left is the old site alone
refused "division by zero" "killed while copying, and begun again"

killed() { # LINE WHAT: killed right after that line of its script; then the old site by hand, or the same again
  archive new site "s|^  $1\$|&\n  kill -9 \$\$|"
  upgrade || true
  [ -d before ] || fail "$2: it was not killed there"
}
killed "mv before.part before" "killed before the files moved"
docker compose up -d --wait --remove-orphans >"$place/log" 2>&1 || fail "the old site does not start: $(cat "$place/log")"
archive broken
refused "division by zero" "killed before the files moved"
killed "docker compose stop redis #.*" "killed after the files moved"
archive broken
refused "division by zero" "killed after the files moved"
killed "docker compose up -d --wait --remove-orphans" "killed before it was confirmed"
[ "$(runs)" = "$after" ] || fail "release $(runs) runs, not the new one"
[ "$(curl -sk -o /dev/null -w '%{http_code}' --connect-to code.test:443:127.0.0.1:18445 https://code.test/api/me)" = 503 ] || fail "it opened without being confirmed"
./site restore </dev/null >"$place/log" 2>&1 && fail "a restore began in an unfinished upgrade"
grep -q "An upgrade is not finished" "$place/log" || fail "it does not say why: $(cat "$place/log")"
archive broken
refused "division by zero" "killed before it was confirmed"

# ── A restore that was tried and undone must not matter to what follows ─────────────────────────
printf '1\nrestore\n' | ./site restore >"$place/log" 2>&1 || fail "no restore: $(cat "$place/log")"
./site restore --undo >"$place/log" 2>&1 || fail "no way back: $(cat "$place/log")"

# ── It succeeds, though someone looks at the database; killed once more before its end ──────────
docker compose exec -T postgres psql -U code -d code -c 'select pg_sleep(900)' >/dev/null 2>&1 &
archive new site 's|^  step=confirmed$|&\n  kill -9 $$|'
upgrade || true
archive new
upgrade || fail "the end that was missing is an error: $(tail -30 "$place/log")"
grep -q "only has to be ended" "$place/log" || fail "it was not killed there: $(cat "$place/log")"
[ "$(runs)" = "$after" ] || fail "release $(runs) runs, not the new one"
docker compose exec -T api python - more "$cookies" "$finished" <"$walk" || fail "the new release does not hold all that was finished"
finished=$((finished + 1))
[ "$(docker compose exec -T postgres psql -U code -d "$(query "select datname from pg_database where datname like 'code%'")" -XAtc "select count(*) from planted")" = 0 ] || fail "it was not migrated, or two databases are left"
[ -z "$(docker ps -q --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME" --filter label=com.docker.compose.service=only-old)" ] || fail "a service of the old release still runs"
ok "release $after runs, with all $finished lessons"

# ── The old program does not come back over it, and its backup does ─────────────────────────────
tar xzf "$old" -C "$place/old" --exclude='*/backups' # the site's own user's by now
docker compose up -d --wait --wait-timeout 60 >"$place/log" 2>&1 && fail "the old release started on the new one's data"
grep -q "of release $after, and this is release $before" <<<"$(docker compose logs --no-color prepare 2>&1)" || fail "prepare does not say why"
tar xzf "$place/new.tar.gz" -C "$place/old" --exclude='*/backups'
docker compose up -d --wait >"$place/log" 2>&1 || fail "the new release did not start again: $(cat "$place/log")"
printf '1\nrestore\n' | ./site restore >"$place/log" 2>&1 || fail "release $after cannot restore what release $before copied: $(cat "$place/log")"
printf '\ncode.test\n' | ./site open >"$place/log" 2>&1 || fail "it did not open: $(cat "$place/log")"
docker compose exec -T api python - restored - <"$walk" >/dev/null 2>"$place/log" || grep -q "/login answered 200" "$place/log" || fail "Ada is not in the copy: $(cat "$place/log")"
ok "the old files are refused, and the old release's backup is restored"
