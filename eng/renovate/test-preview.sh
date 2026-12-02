#!/usr/bin/env bash
# Exercise the production lookup against a deterministic, file-backed registry.
set -Eeuo pipefail
preview=$(realpath "$(dirname "$0")/preview.sh")
fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
mkdir "$fixture/base"
cd "$fixture/base"
git init --quiet
printf 'demo=1.0.0\n' >version.txt
printf '{"releases":[{"version":"1.0.0"},{"version":"2.0.0"},{"version":"3.0.0"}]}\n' >releases.json
cat >renovate.json <<'JSON'
{
  "enabledManagers": ["custom.regex"],
  "customManagers": [{
    "customType": "regex",
    "managerFilePatterns": ["/^version\\.txt$/"],
    "matchStrings": ["demo=(?<currentValue>[^\\s]+)"],
    "depNameTemplate": "demo",
    "datasourceTemplate": "custom.fixture",
    "versioningTemplate": "semver"
  }],
  "customDatasources": {"fixture": {"defaultRegistryUrlTemplate": "file://releases.json"}}
}
JSON
git add -- version.txt releases.json renovate.json
git -c core.hooksPath=/dev/null -c user.name=fixture -c user.email=fixture@example.invalid \
  commit --quiet -m 'Lookup fixture'

"$preview" "$@" renovate.json "$fixture/base-report.json"
jq -e '[.repositories.local.packageFiles.regex[].deps[].updates[].newVersion] == ["3.0.0"]' \
  "$fixture/base-report.json" >/dev/null
jq '.packageRules = [{"matchPackageNames":["demo"],"allowedVersions":"<3"}]' \
  renovate.json >"$fixture/proposed.json"
# Only committed base manifests and the supplied JSON should affect the preview.
printf 'demo=2.0.0\n' >version.txt
"$preview" "$@" "$fixture/proposed.json" "$fixture/proposed-report.json"
jq -e '.repositories.local.packageFiles.regex[0].deps[0] |
  .currentValue == "1.0.0" and [.updates[].newVersion] == ["2.0.0"]' \
  "$fixture/proposed-report.json" >/dev/null
printf '{"enabledManagers":42}\n' >"$fixture/invalid.json"
if "$preview" "$@" "$fixture/invalid.json" "$fixture/invalid-report.json"; then
  echo 'Invalid candidate passed lookup validation.' >&2
  exit 1
fi
[[ ! -e "$fixture/invalid-report.json" ]]
