#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
project="$here/LiteAgensh.WorkspaceTrace.csproj"
output=${1:?Supply an output directory for the NDJSON and TLC logs}
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT

dotnet restore --locked-mode "$project"
dotnet build --no-restore --configuration Release --output "$build" "$project"
python3 "$here/capture.py" "$build/LiteAgensh.WorkspaceTrace.dll" "$output"
python3 "$here/check_suite.py" "$output"
