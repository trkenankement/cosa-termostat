#!/usr/bin/env bash
# Input: published release tag names, one per line.
set -euo pipefail
manifest=custom_components/cosa_termostat/manifest.json
year=$(TZ=Europe/Istanbul date +%Y)
latest=$(awk -F. -v prefix="v$year" '$1 == prefix && NF == 2 && $2 ~ /^[1-9][0-9]*$/ {if ($2+0 > n) n=$2+0} END {print n+0}')
version="$year.$((latest + 1))"
first=$(grep -m1 '^## ' CHANGELOG.md)
case "$first" in
  '## Yayımlanmamış'|'## Unreleased') ;;
  *) echo "No pending release notes"; exit 0 ;;
esac
awk '/^## / {if (found) exit; found=1; next} found && /^- / {bullet=1} END {exit !bullet}' CHANGELOG.md
current=$(jq -er '.version' "$manifest")
if [[ "$current" == "$version" ]]; then
  echo "Already prepared $version. Add changes to the existing section." >&2
  exit 1
fi
grep -Fxq "## $current" CHANGELOG.md
if grep -Fxq "## $version" CHANGELOG.md; then exit 1; fi
sed -i "0,/^## /s/^## .*/## $version/" CHANGELOG.md
sed -i -E 's/^  "version": "[0-9]+\.[0-9]+"/  "version": "'"$version"'"/' "$manifest"
test "$(jq -er '.version' "$manifest")" = "$version"
echo "Prepared $version"
