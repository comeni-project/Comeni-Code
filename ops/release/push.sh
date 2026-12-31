#!/usr/bin/env bash
# Push the images `build.sh` left in `release/`, and write the fingerprint the registry gives each
# to `pushed/fingerprints` (self-hosting part 6, L3). It builds nothing.
set -euo pipefail
# shellcheck source=ops/release/common.sh
source ops/release/common.sh
unpublished

mkdir -p pushed
: > pushed/fingerprints
for image in "${IMAGES[@]}"; do
  docker load -q -i "release/$image.tar"
  docker tag "$image" "$REGISTRY/$image:release-$NUMBER"
  docker push "$REGISTRY/$image:release-$NUMBER" | tee push.log
  found=$(sed -nE "s/^release-$NUMBER: digest: (sha256:[0-9a-f]{64}) .*/\1/p" push.log)
  [ -n "$found" ] || refuse "The registry gave $image no fingerprint"
  echo "$image $REGISTRY/$image@$found" >> pushed/fingerprints
done
cat pushed/fingerprints
