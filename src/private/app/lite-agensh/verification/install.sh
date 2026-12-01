#!/usr/bin/env bash
# Install the Linux x86-64 proof tools outside the repository.
set -euo pipefail

dest=$(realpath -m "${1:?Pass the verification tools directory}")
mode=${2:-all}
case "$mode" in
all | model | scalar) ;;
*)
  echo "Expected proof mode all, model or scalar" >&2
  exit 2
  ;;
esac

mkdir -p "$dest"
cd "$dest"

archive() {
  local url=$1 name=${1##*/} sha=$2
  if ! test -f "$name"; then
    curl --fail --location --retry 3 --output "$name.partial" "$url"
    mv "$name.partial" "$name"
  fi
  echo "$sha  $name" | sha256sum --check
  tar xzf "$name"
}
if [[ "$mode" != scalar ]]; then
  archive https://github.com/hcoona/ci-toolchain-artifacts/releases/download/tlaps-e4d66f4/tlapm-1.6.0-pre-x86_64-linux-gnu.tar.gz \
    334536e18d72bdceedbe324d149465a98795650dc709c8ea714f198e7a96dd56
fi

if [[ "$mode" != model ]]; then
  archive https://github.com/FStarLang/FStar/releases/download/v2026.11.22/fstar-v2026.11.22-Linux-x86_64.tar.gz \
    124f97a631c3c436078ba99852a3fc854632853dd167ff84caf9879b3a3d0a8f
  pin=68787f0d828dea85434e6ff75eab0c19f3fa17dc
  if ! test -d pal-csharp; then
    git init -q pal-csharp
    git -C pal-csharp fetch --depth 1 https://github.com/FStarLang/pal-csharp.git "$pin"
    git -C pal-csharp checkout --detach "$pin"
  fi
  test "$(git -C pal-csharp rev-parse HEAD)" = "$pin"
  git -C pal-csharp diff --quiet HEAD
  dotnet build pal-csharp/src/Pal.Tool/Pal.Tool.csproj --configuration Release -p:TargetFrameworks=net10.0
fi
