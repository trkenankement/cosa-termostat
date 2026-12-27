#!/usr/bin/env bash
set -euo pipefail
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
sed 's/^year=.*/year=2027/' tools/release_plan.sh > "$temp/plan.sh"
cd "$temp"
mkdir -p custom_components/cosa_termostat
echo '{"version":"2027.1"}' > custom_components/cosa_termostat/manifest.json
export GITHUB_RUN_NUMBER=42
export GITHUB_REF=refs/heads/dev
test "$(bash plan.sh beta <<< v2026.10)" = v2027.1b42
if bash plan.sh stable </dev/null; then exit 1; fi
export GITHUB_REF=refs/heads/main
test "$(bash plan.sh stable <<< v2027.1b42)" = v2027.1
if bash plan.sh beta </dev/null; then exit 1; fi
if bash plan.sh stable <<< v2027.1; then exit 1; fi
