"""Check the proofs and the C# contracts compiled into LiteAgensh."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from contracts import relations

HERE = Path(__file__).resolve().parent
APP = HERE.parent
PAL_COMMIT = "68787f0d828dea85434e6ff75eab0c19f3fa17dc"
FSTAR_COMMIT = "6e901139c6d8c01ba13d15429e0a0b14d12cb7dd"


def _invoke(
    *command: str | Path, cwd: Path | None = None, capture: bool = False
) -> str:
    # Paths and flags come from this verification run. Pass an argument vector.
    result = subprocess.run(  # noqa: S603
        command, cwd=cwd, check=True, text=True, capture_output=capture
    )
    return result.stdout.strip() if capture else ""


def _tlaps(tools: Path, work: Path, generated: str) -> None:
    prover = tools / "tlapm/bin/tlapm"
    if _invoke(prover, "--version", capture=True) != "e4d66f4":
        msg = "Expected the pinned TLAPS build."
        raise ValueError(msg)
    for model in (APP / "specs").glob("*.tla"):
        shutil.copyfile(model, work / model.name)
    (work / "KernelContracts.tla").write_text(generated, encoding="utf-8")
    proofs = sorted(HERE.glob("*.tlaps"))
    if not proofs:
        msg = "No TLA+ proof entry points found."
        raise ValueError(msg)
    for proof in proofs:
        shutil.copyfile(proof, work / proof.with_suffix(".tla").name)
    for proof in proofs:
        _invoke(
            prover,
            "--strict",
            "--threads",
            "2",
            proof.with_suffix(".tla").name,
            cwd=work,
        )


def _pulse(tools: Path, work: Path, source: Path, methods: set[str]) -> None:
    fstar = tools / "fstar/bin/fstar.exe"
    pal = tools / "pal-csharp"
    if f"commit={FSTAR_COMMIT}" not in _invoke(
        fstar, "--version", capture=True
    ):
        msg = "Expected the pinned F*/Pulse build."
        raise ValueError(msg)
    if (
        _invoke("git", "-C", pal, "rev-parse", "HEAD", capture=True)
        != PAL_COMMIT
    ):
        msg = "Expected the pinned PAL-CS source."
        raise ValueError(msg)
    _invoke("git", "-C", pal, "diff", "--quiet", "HEAD")
    out = work / "pulse"
    out.mkdir()
    translator = pal / "src/Pal.Tool/bin/Release/net10.0/palcs.dll"
    _invoke("dotnet", translator, "-o", out, source)
    diagnostics = json.loads((out / "diagnostics.json").read_text("utf-8"))
    if diagnostics:
        msg = f"PAL translation diagnostics {diagnostics}"
        raise ValueError(msg)
    modules = sorted(out.glob("Func_*.fst"))
    expected = {f"Func_Transitions_{method}" for method in methods}
    if not expected or {module.stem for module in modules} != expected:
        msg = "Translated methods differ from the runtime's contract methods."
        raise ValueError(msg)
    for module in modules:
        body = module.read_text(encoding="utf-8")
        if re.search(r"\b(admit|admit_smt_queries|assume|lax)\b", body):
            msg = f"Unverified declaration or flag in {module.name}"
            raise ValueError(msg)
        _invoke(
            fstar,
            "--include",
            pal / "pulse",
            "--include",
            out,
            module,
            cwd=work,
        )


def main() -> None:
    """Run the selected verification tools with fresh proof inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tools",
        type=Path,
        required=True,
        help="Directory prepared by install.sh",
    )
    parser.add_argument("--only", choices=("tlaps", "pulse"))
    args = parser.parse_args()
    tools = args.tools.resolve()
    source = APP / "Kernel/Transitions.cs"
    generated, methods = relations(source.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="lite-agensh-proof-") as temporary:
        work = Path(temporary)
        if args.only != "pulse":
            _tlaps(tools, work, generated)
        if args.only != "tlaps":
            _pulse(tools, work, source, methods)


if __name__ == "__main__":
    main()
