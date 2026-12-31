#!/usr/bin/env bash
# Build release NUMBER's images, run and check them, and leave them in `release/` with what each
# one holds (self-hosting part 6, L3). It publishes nothing, and its token cannot.
set -euo pipefail
# shellcheck source=ops/release/common.sh
source ops/release/common.sh

# The lessons a new site opens with (self-hosting part 7, I6), from where every site takes them.
CONTENT="${CONTENT:-$(sed -n 's/^PUBLISHED = "\(http[^"]*\)".*/\1/p' apps/api/src/code_api/config/env.py)}"
mkdir -p release
curl -fsSL "$CONTENT" -o release/content.tar.gz \
  || refuse "No published lessons at $CONTENT. A site cannot open without any: publish them first."

[ -f .env ] || cp .env.example .env
# One plain image each, so what is checked, saved and pushed is one thing.
export BUILDX_NO_DEFAULT_ATTESTATIONS=1
docker compose build --build-arg "CODE_RELEASE=$NUMBER"
docker compose up -d --wait --wait-timeout 180
ops/stack-check.sh
said=$(curl -s -D - -o /dev/null "${CODE_STACK_URL:-http://127.0.0.1:8090}/api/me" | tr -d '\r' \
  | sed -n 's/^comeni-code-release: //Ip')
page=$(curl -sf "${CODE_STACK_URL:-http://127.0.0.1:8090}/")
grep -q "name=\"code-release\" content=\"$NUMBER\"" <<<"$page" || refuse "The pages do not say they are release $NUMBER"
[ "$said" = "$NUMBER" ] || refuse "The API says it is release '$said', not $NUMBER"

: > release/contents
for image in "${IMAGES[@]}"; do
  docker save "$image" -o "release/$image.tar"
  echo "$image $(contents "release/$image.tar")" >> release/contents
done
# The images a site runs that are not ours, as compose.yaml pins them.
docker compose config --format json \
  | jq -r '.services | "postgres \(.postgres.image)\nredis \(.redis.image)"' > release/others
cat release/contents release/others
