#!/usr/bin/env bash
set -Eeuo pipefail

# Hatch invokes the manifest-pinned nbgv while uv resolves workspace metadata.
dotnet tool restore
uv lock --upgrade --dry-run
