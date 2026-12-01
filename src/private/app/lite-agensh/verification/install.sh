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

download() {
  local url=$1 file=$2 sha=$3
  if ! test -f "$file"; then
    curl --fail --location --retry 3 --output "$file.partial" "$url"
    echo "$sha  $file.partial" | sha256sum --check
    mv "$file.partial" "$file"
  else
    echo "$sha  $file" | sha256sum --check
  fi
}
if [[ "$mode" != scalar ]]; then
  command -v make >/dev/null
  installer=tlaps-1.5.0-x86_64-linux-gnu-inst.bin
  download "https://github.com/tlaplus/tlapm/releases/download/202210041448/$installer" \
    "$installer" ebb7a3f271bdb564f74cb0a2767ef7b9ff7045621a9be7c50d363a03c2e6f08a
  chmod u+x "$installer"
  mkdir -p tlaps-1.5.0
  "./$installer" -d "$dest/tlaps-1.5.0"
fi

if [[ "$mode" != model ]]; then
  archive=fstar-v2026.11.22-Linux-x86_64.tar.gz
  download "https://github.com/FStarLang/FStar/releases/download/v2026.11.22/$archive" \
    "$archive" 124f97a631c3c436078ba99852a3fc854632853dd167ff84caf9879b3a3d0a8f
  tar xzf "$archive"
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
