#!/usr/bin/env bash
set -Eeuo pipefail

candidate_manifest=$(mktemp .apm-renovate.XXXXXX)
cp -p -- apm.yml "$candidate_manifest"

restore_candidate() {
  mv -- "$candidate_manifest" apm.yml
}

# Renovate writes the candidate manifest over its base checkout before this
# task runs. APM needs receipts for the base deployment on a fresh runner.
trap restore_candidate EXIT
git show HEAD:apm.yml >apm.yml
mise exec --locked github:microsoft/apm -- apm install --frozen --no-policy
restore_candidate
trap - EXIT

exec mise exec --locked github:microsoft/apm -- apm install --no-frozen --no-policy
