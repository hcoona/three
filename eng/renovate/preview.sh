#!/usr/bin/env bash
# Run from a trusted Git checkout. Only the repository-scoped JSON comes from the PR.
set -Eeuo pipefail

if [[ $# -ne 5 ]]; then
  echo 'Usage: preview.sh NODE RENOVATE VALIDATOR CANDIDATE_JSON REPORT_JSON' >&2
  exit 2
fi
node_path=$(realpath "$1")
renovate=$(realpath "$2")
validator=$(realpath "$3")
candidate=$(realpath "$4")
report=$(realpath -m "$5")
controller=$(cd "$(dirname "$0")/../.." && pwd -P)

scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
mkdir -p "$scratch/repository" "$scratch/home" "$scratch/tool-data" "$scratch/tmp"
git archive --format=tar HEAD | tar -x -C "$scratch/repository"
cd "$scratch/repository"
cp -- "$candidate" renovate.json

# The runner token, credential helpers, package-manager settings and inherited
# Renovate options are unavailable to the validator and lookup process.
preview_env=(
  env -i "PATH=$(dirname "$node_path"):/usr/bin:/bin" "HOME=$scratch/home"
  "TMPDIR=$scratch/tmp" LANG=C.UTF-8 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
  "GIT_CEILING_DIRECTORIES=$scratch" GIT_TERMINAL_PROMPT=0
  "RENOVATE_CONFIG_FILE=$controller/.github/renovate/preview.cjs"
  "RENOVATE_BASE_DIR=$scratch/tool-data" LOG_FORMAT=json
)
"${preview_env[@]}" "$node_path" "$validator" --strict --no-global renovate.json
"${preview_env[@]}" "$node_path" "$controller/eng/renovate/check-post-upgrade-commands.mjs" \
  "$renovate" renovate.json "$controller/.github/renovate/global.cjs"
"${preview_env[@]}" RENOVATE_REPORT_TYPE=file "RENOVATE_REPORT_PATH=$scratch/lookup.json" \
  "$node_path" "$renovate"

# A missing report is an execution failure. Zero proposed updates is a valid result.
jq -e '.repositories.local.packageFiles | type == "object"' "$scratch/lookup.json" >/dev/null
cp -- "$scratch/lookup.json" "$report"
jq -r '.repositories.local.packageFiles | [.[][] | .deps[]?] |
  "Dependencies: \(length). Proposed updates: \(map(.updates | length) | add // 0)."' "$report"
