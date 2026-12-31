#!/usr/bin/env bash
# Pull both images as a stranger would, and only if they hold what was checked, and the archive names
# them, make release NUMBER of COMMIT (self-hosting part 6, L3 to L5). BEFORE is the release before, blank for the first; NOTES
# what the person who pressed the button typed.
set -euo pipefail
# shellcheck source=ops/release/common.sh
source ops/release/common.sh
[[ ${COMMIT:-} =~ ^[0-9a-f]{40}$ ]] || refuse "COMMIT is the one that was built, in full"
TAG="release-$NUMBER"
unpublished

{
  echo "number: $NUMBER"
  echo "commit: $COMMIT"
  echo "images:"
} > release.yaml
# The archive that was installed and tried, which must name these very images.
compose=$(tar -xzOf comeni-code-site.tar.gz comeni-code-site/compose.yaml)
while read -r image fingerprint; do
  pull_as_a_stranger "$fingerprint"
  docker save "$fingerprint" -o pulled.tar
  checked=$(sed -n "s/^$image //p" release/contents)
  held=$(contents pulled.tar)
  rm pulled.tar
  [ "$held" = "$checked" ] || refuse "$fingerprint holds $held, and what was checked is $checked"
  grep -qxF "  image: $fingerprint" <<<"$compose" || grep -qxF "    image: $fingerprint" <<<"$compose" \
    || refuse "the archive that was tried does not name $fingerprint"
  echo "  ${image#comeni-code-}: $fingerprint" >> release.yaml
done < pushed/fingerprints
sed 's/^\([a-z]*\) /  \1: /' release/others >> release.yaml
[ "$(grep -c '@sha256:' release.yaml)" = 4 ] || refuse "release.yaml does not name four images"
cat release.yaml

# A run that was stopped may have left a draft, which nobody ever saw.
gh api --paginate "repos/$GITHUB_REPOSITORY/releases" \
  --jq ".[] | select(.draft and .tag_name == \"$TAG\") | .id" \
  | while read -r id; do gh api --method DELETE "repos/$GITHUB_REPOSITORY/releases/$id"; done

printf '%s\n' "${NOTES:-}" > notes.md
listed=()
[ -z "${BEFORE:-}" ] || listed=(--generate-notes --notes-start-tag "$BEFORE")
# On the commit that was built: main may have moved since. If its workflows changed, GitHub refuses
# this token, whatever `gh` advises.
stale="GitHub would not make it. If main's workflows changed since this run began, press the button again."
gh release create "$TAG" release.yaml comeni-code-site.tar.gz --repo "$GITHUB_REPOSITORY" --draft --prerelease \
  --target "$COMMIT" --title "Release $NUMBER" --notes-file notes.md "${listed[@]}" || refuse "$stale"
gh release edit "$TAG" --repo "$GITHUB_REPOSITORY" --draft=false || refuse "$stale"

at=$(gh api "repos/$GITHUB_REPOSITORY/commits/$TAG" --jq .sha)
[ "$at" = "$COMMIT" ] || refuse "$TAG is on $at, and $COMMIT was built"
[ "$(gh api "repos/$GITHUB_REPOSITORY/releases/tags/$TAG" --jq .immutable)" = true ] \
  || refuse "$TAG is published but can still be changed: turn immutable releases on."
echo "Published release $NUMBER, from $COMMIT." | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
