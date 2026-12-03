#!/usr/bin/env bash
set -Eeuo pipefail

# APM fetches these public packages anonymously and rejects credential-bearing
# URL rewrites. Clear the injected configuration until Renovate can omit Git
# authentication for this task.
# https://github.com/renovatebot/renovate/discussions/48580
unset GIT_CONFIG_COUNT "${!GIT_CONFIG_KEY_@}" "${!GIT_CONFIG_VALUE_@}"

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
