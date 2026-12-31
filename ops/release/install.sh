#!/usr/bin/env bash
# Make the archive release NUMBER publishes, around the images the registry holds, and install it as
# an institution would (self-hosting part 7, I11). It publishes nothing, and its token cannot.
set -euo pipefail
# shellcheck source=ops/release/common.sh
source ops/release/common.sh

while read -r image fingerprint; do
  pull_as_a_stranger "$fingerprint"
  declare "${image#comeni-code-}=$fingerprint"
done < pushed/fingerprints
# shellcheck disable=SC2154 # `api` and `web` are declared above
python3 ops/site/pack.py --api "$api" --web "$web" --content release/content.tar.gz \
  comeni-code-site.tar.gz
ops/site/check.sh comeni-code-site.tar.gz
# From what institutions run today to this one (self-hosting part 9); the first has nothing before it.
if [ -n "${BEFORE:-}" ]; then
  gh release download "$BEFORE" --repo "$GITHUB_REPOSITORY" --pattern comeni-code-site.tar.gz --dir before
  ops/site/upgrade.sh before/comeni-code-site.tar.gz comeni-code-site.tar.gz
fi
