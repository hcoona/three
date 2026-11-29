#!/usr/bin/env bash
# Check the exact compiled transition file and its model relations on Linux.
set -euo pipefail

proofs=$(cd "$(dirname "$0")" && pwd)
app=$(dirname "$proofs")
tools=$(realpath "${1:?Pass the installed proof tools directory}")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

dotnet run --project "$proofs/LiteAgensh.Proofs.csproj" -- "$app/Kernel/Transitions.cs" "$work"
cp "$app"/specs/*.tla "$work/"
sany="$work/sany"
sany_modules=()
for module in "$proofs"/*.tlaps; do
  name="$(basename "$module" .tlaps).tla"
  cp "$module" "$work/$name"
  sany_modules+=("$sany/$name")
done
cd "$work"

prover="$tools/tlapm/bin/tlapm"
test "$("$prover" --version)" = e4d66f4
mkdir "$sany"
cp "$work"/*.tla "$("$prover" --where)"/*.tla "$sany/"
python3 "$app/../../../../eng/scripts/tla.py" sany -- "${sany_modules[@]}"
for module in "$proofs"/*.tlaps; do
  "$prover" --strict --threads 2 --stretch 2 "$(basename "$module" .tlaps).tla"
done

pal="$tools/pal-csharp"
fstar="$tools/fstar/bin/fstar.exe"
"$fstar" --version | grep -F 'commit=6e901139c6d8c01ba13d15429e0a0b14d12cb7dd'
test "$(git -C "$pal" rev-parse HEAD)" = 68787f0d828dea85434e6ff75eab0c19f3fa17dc
git -C "$pal" diff --quiet HEAD
out="$work/pulse"
dotnet "$pal/src/Pal.Tool/bin/Release/net10.0/palcs.dll" -o "$out" "$app/Kernel/Transitions.cs"
test "$(tr -d '[:space:]' <"$out/diagnostics.json")" = '[]'
find "$out" -maxdepth 1 -name 'Func_*.fst' -printf '%f\n' | LC_ALL=C sort >translated.txt
diff -u modules.txt translated.txt
while IFS= read -r module; do
  if grep -Eq '\b(admit|admit_smt_queries|assume|lax)\b' "$out/$module"; then
    echo "Unverified declaration in $module" >&2
    exit 1
  fi
  "$fstar" --include "$pal/pulse" --include "$out" "$out/$module"
done <modules.txt
