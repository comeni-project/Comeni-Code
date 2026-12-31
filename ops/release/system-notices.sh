#!/bin/sh
# What an image has beside our own packages, for its notices (self-hosting part 6, L8): each system
# package's version, where its licence is and where its exact source is published; then Python, which
# its base image builds outside the system's packages. Fails when one has no licence, or none is found.
set -eu

list=$(mktemp)
# shellcheck disable=SC2016 # dpkg's own fields
dpkg-query -W -f '${Package}\t${Version}\t${source:Package}\t${source:Version}\n' >"$list"
[ -s "$list" ] || { echo "no system packages were found" >&2; exit 1; }

echo
echo "== System packages =="
while IFS="$(printf '\t')" read -r name version source source_version; do
  text=/usr/share/doc/$name/copyright
  [ -s "$text" ] || { echo "$name: it has no licence text" >&2; exit 1; }
  case "$name" in
    nginx*) from="https://nginx.org/packages/mainline/debian/pool/nginx/n/$source/" ;;
    *) from="https://snapshot.debian.org/package/$source/$source_version/" ;;
  esac
  printf '\n%s %s\n  %s\n  %s\n' "$name" "$version" "$text" "$from"
done <"$list"
rm "$list"

command -v python3 >/dev/null || exit 0
lib=$(python3 -c 'import sys, sysconfig; print(sysconfig.get_path("stdlib", vars={"installed_base": sys.base_prefix}))')
printf '\n== Python, and pip ==\n\n'
for text in "$lib/LICENSE.txt" "$lib"/site-packages/pip-*.dist-info/licenses/LICENSE.txt; do
  [ -s "$text" ] || { echo "$text: not there" >&2; exit 1; }
  echo "  $text"
done
