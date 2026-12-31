#!/usr/bin/env bash
set -euo pipefail
script="$PWD/tools/rollback_package.sh"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
cd "$temp"
git init -q
git config user.name Test
git config user.email test@example.invalid
mkdir -p custom_components/cosa_termostat
for tag in v2026.15 2027.01; do
  printf '{"domain":"cosa_termostat","version":"%s"}\n' "${tag#v}" > custom_components/cosa_termostat/manifest.json
  git add custom_components; git commit -qm "$tag"; git tag "$tag"
  bash "$script" "$tag"; sha256sum -c "cosa-$tag.zip.sha256"
  python3 -c 'import sys, zipfile; print(zipfile.ZipFile(sys.argv[1]).read("custom_components/cosa_termostat/manifest.json").decode())' "cosa-$tag.zip" | jq -e --arg v "${tag#v}" '.version == $v'
done
for tag in 2027.01.0b42 2027.1 v2026.00; do
  if bash "$script" "$tag"; then exit 1; fi
done
