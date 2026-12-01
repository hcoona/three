#!/usr/bin/env bash
set -euo pipefail

root=$(git rev-parse --show-toplevel)
evidence=${1:?Supply an absolute evidence directory}
case "$evidence" in
/*) ;;
*)
  echo 'Evidence directory must be absolute.' >&2
  exit 1
  ;;
esac
cd "$root"
python3 "$root/src/private/app/workflow-delivery/verification/release/replay.py" --evidence "$evidence"
