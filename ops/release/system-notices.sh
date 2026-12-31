#!/bin/sh
# The system's packages in an image, for its notices (self-hosting part 6, L8): each one's version,
# where its licence is, and where its exact source is published. Fails when one has no licence.
set -eu

echo
echo "== System packages =="
# shellcheck disable=SC2016 # dpkg's own fields
dpkg-query -W -f '${Package}\t${Version}\t${source:Package}\t${source:Version}\n' |
  while IFS="$(printf '\t')" read -r name version source source_version; do
    text=/usr/share/doc/$name/copyright
    [ -s "$text" ] || { echo "$name: it has no licence text" >&2; exit 1; }
    case "$name" in
      nginx*) from="https://nginx.org/packages/mainline/debian/pool/nginx/n/$source/" ;;
      *) from="https://snapshot.debian.org/package/$source/$source_version/" ;;
    esac
    printf '\n%s %s\n  %s\n  %s\n' "$name" "$version" "$text" "$from"
  done
