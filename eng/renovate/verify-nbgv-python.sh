#!/usr/bin/env bash
set -Eeuo pipefail

# Hatch invokes the manifest-pinned nbgv while uv resolves workspace metadata.
dotnet tool restore

case "${1:-}" in
--locked)
  # A current uv.lock can bypass Hatch metadata generation. Exercise the SDK
  # and pinned NBGV directly for each NBGV-backed workspace package.
  for project in \
    src/private/app/azureauth-credprovider/python \
    src/sample/nbgv-hatch-demo \
    tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-python; do
    dotnet tool run nbgv get-version --format json --project "$project"
  done
  uv lock --locked
  ;;
--upgrade)
  uv lock --upgrade --dry-run
  ;;
*)
  echo "Usage: $0 --locked|--upgrade" >&2
  exit 2
  ;;
esac
