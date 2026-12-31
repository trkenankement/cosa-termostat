#!/usr/bin/env bash
# Only extract files tracked in the integration directory of a published stable tag.
set -euo pipefail
tag=$1
[[ "$tag" =~ ^(v[0-9]{4}\.[1-9][0-9]*|[0-9]{4}\.(0[1-9]|[1-9][0-9]+))$ ]]
dir=custom_components/cosa_termostat
commit=$(git rev-parse --verify "refs/tags/$tag^{commit}")
git show "$commit:$dir/manifest.json" | jq -e --arg v "${tag#v}" '.domain == "cosa_termostat" and .version == $v' >/dev/null
git archive --format=zip --output="cosa-$tag.zip" "$commit" -- "$dir"
python3 -c 'import sys, zipfile; archive = zipfile.ZipFile(sys.argv[1]); sys.exit(archive.testzip() is not None)' "cosa-$tag.zip"
sha256sum "cosa-$tag.zip" > "cosa-$tag.zip.sha256"
echo "$tag $commit"
