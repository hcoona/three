#!/usr/bin/env bash
# Check the model refinements and the compiled scalar transitions on Linux.
set -euo pipefail

proofs=$(cd "$(dirname "$0")" && pwd)
app=$(dirname "$proofs")
tools=$(realpath "${1:?Pass the installed proof tools directory}")
mode=${2:-all}
case "$mode" in
all | model | scalar) ;;
*)
  echo "Expected proof mode all, model or scalar" >&2
  exit 2
  ;;
esac

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

if [[ "$mode" != scalar ]]; then
  cp "$app"/specs/*.tla "$work/"
  sany="$work/sany"
  modules=()
  for module in "$proofs"/*.tlaps; do
    name="$(basename "$module" .tlaps).tla"
    cp "$module" "$name"
    modules+=("$name")
  done

  prover="$tools/tlaps-1.5.0/bin/tlapm"
  test "$("$prover" --version)" = 1.5.0
  mkdir "$sany"
  cp "$work"/*.tla "$("$prover" --where)"/*.tla "$sany/"
  python3 "$app/../../../../eng/scripts/tla.py" sany -- "${modules[@]/#/$sany/}"
  "$prover" --summary "${modules[@]}" >proof-summary.txt
  python3 "$proofs/check_tlaps_summary.py" proof-summary.txt "${modules[@]}"
  for module in "${modules[@]}"; do
    "$prover" --threads 2 --stretch 2 "$module"
  done
fi

if [[ "$mode" != model ]]; then
  pal="$tools/pal-csharp"
  fstar="$tools/fstar/bin/fstar.exe"
  "$fstar" --version | grep -F 'commit=6e901139c6d8c01ba13d15429e0a0b14d12cb7dd'
  test "$(git -C "$pal" rev-parse HEAD)" = 68787f0d828dea85434e6ff75eab0c19f3fa17dc
  git -C "$pal" diff --quiet HEAD

  out="$work/pulse"
  dotnet "$pal/src/Pal.Tool/bin/Release/net10.0/palcs.dll" -o "$out" "$app/Kernel/Transitions.cs"
  test "$(tr -d '[:space:]' <"$out/diagnostics.json")" = '[]'
  modules=(Func_Transitions_Account.fst Func_Transitions_Reserve.fst)
  find "$out" -maxdepth 1 -name 'Func_*.fst' -printf '%f\n' | LC_ALL=C sort >translated.txt
  printf '%s\n' "${modules[@]}" | diff -u - translated.txt
  for module in "${modules[@]}"; do
    if grep -Eq '\b(admit|admit_smt_queries|assume|lax)\b' "$out/$module"; then
      echo "Unverified declaration in $module" >&2
      exit 1
    fi
    if ! grep -Eq '^[[:space:]]+ensures[[:space:]]+pure[[:space:]]+\(' "$out/$module"; then
      echo "Missing postcondition in $module" >&2
      exit 1
    fi
    "$fstar" --include "$pal/pulse" --include "$out" "$out/$module"
  done
fi
