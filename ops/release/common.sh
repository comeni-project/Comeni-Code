# shellcheck shell=bash
# What the release's scripts share (self-hosting part 6, L3). NUMBER is the release's.
REGISTRY="${REGISTRY:-ghcr.io/comeni-project}"
# shellcheck disable=SC2034 # the scripts that source this read it
IMAGES=(comeni-code-api comeni-code-web)

refuse() {
  echo "::error::$1" >&2
  exit 1
}

[[ ${NUMBER:-} =~ ^[1-9][0-9]*$ ]] || refuse "NUMBER is the release's, a whole number"

# An old run started again must not touch a number that is out.
unpublished() {
  local out
  out=$(gh api --paginate "repos/$GITHUB_REPOSITORY/releases" \
    --jq '.[] | select(.draft | not) | .tag_name')
  ! grep -qx "release-$NUMBER" <<<"$out" || refuse \
    "Release $NUMBER is already published. Press the button for a new one."
}

# With no sign-in at all, whatever this machine holds.
pull_as_a_stranger() { # an image, by fingerprint
  local nobody
  nobody=$(mktemp -d)
  docker --config "$nobody" pull -q "$1" >/dev/null || refuse \
    "$1 cannot be pulled without signing in. Make the package public (its page, Package settings, Change visibility), then run this job again."
}

# An image's contents, whoever holds it: its config's digest, which a push does not change. The
# fingerprint a registry gives is of the packed layers, and may not exist until they are pushed.
contents() { # a file `docker save` wrote
  tar -xOf "$1" manifest.json | jq -er '.[0].Config | sub("^blobs/sha256/"; "") | sub("\\.json$"; "")'
}
