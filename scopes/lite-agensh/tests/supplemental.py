"""Explicit platform, artifact and deductive jobs, not placeholders in Linux CI."""

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

from repo.scripts import ci, native_locations, trx

from .lite_workspace.evidence import MODELS, OWNER, root, verify_model, verify_traces
from .test_inputs import ROOT, SCENARIOS, modules, sany

PROOFS = (
    "CausalStreamProof",
    "EpochLifecycleRefinementProof",
    "OrganizationReachabilityProof",
    "OrganizationRefinementProof",
    "OrganizationSafetyProof",
    "OrganizationStreamProof",
    "OrganizationTurnProof",
    "OrganizationWorkspaceAtomicProof",
    "OrganizationWorkspaceProof",
    "OsScopeRefinementProof",
    "WorkspaceCasProof",
    "WorkspaceCasSafetyProof",
)
PAL = "68787f0d828dea85434e6ff75eab0c19f3fa17dc"


def test_controlled(tmp_path: Path) -> None:
    """Require a native result for every selected row on this platform."""
    output = tmp_path / "bin"
    subprocess.run(
        [
            "dotnet",
            "build",
            SCENARIOS,
            "-c",
            "Release",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            tmp_path / "build",
            "-o",
            output,
        ],
        cwd=ROOT,
        check=True,
    )
    app = output / "LiteAgensh.Tests.dll"
    listing = subprocess.check_output(["dotnet", app, "--list-tests", "json"], cwd=ROOT)
    found = native_locations.discover_mtp(listing)
    ids = [case["uid"] for case in found.cases]
    assert not found.ambiguous and len(ids) == len(set(ids)) >= 53
    label = "LiteAgensh.Tests"
    observed = ci.Verdict()
    observed.select(label, ids)
    result = subprocess.run(
        [
            "dotnet",
            app,
            "--report-trx",
            "--report-trx-filename",
            "controlled.trx",
            "--results-directory",
            tmp_path,
        ],
        cwd=ROOT,
        check=False,
    )
    trx.project(
        observed, label, app, "mtp", ids, (tmp_path / "controlled.trx").read_bytes()
    )
    assert result.returncode == 0 and not observed.failures and not observed.gaps, (
        result.returncode,
        observed.failures,
        observed.gaps,
    )


def test_evidence(tmp_path: Path) -> None:
    """The job must retain the declared files after pytest's own cleanup."""
    assert os.environ.get("LITEAGENSH_EVIDENCE")
    output = root(tmp_path)
    verify_traces(output / "workspace")
    for config in MODELS:
        verify_model(output / "models" / config, config)


def cache() -> Path | None:
    if directory := os.environ.get("LITEAGENSH_PROOF_CACHE"):
        return Path(directory).resolve(strict=True)
    return None


def archive(work: Path, url: str, digest: str) -> None:
    dest = work / url.rsplit("/", 1)[-1]
    if existing := cache():
        shutil.copyfile(existing / dest.name, dest)
    else:
        subprocess.run(
            ["curl", "--fail", "--location", "--retry", "3", "--output", dest, url],
            check=True,
        )
    with dest.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == digest, dest.name
    subprocess.run(["tar", "xzf", dest], cwd=work, check=True)


def test_model_proofs(tmp_path: Path) -> None:
    archive(
        tmp_path,
        "https://github.com/hcoona/ci-toolchain-artifacts/releases/download/tlaps-e4d66f4/tlapm-1.6.0-pre-x86_64-linux-gnu.tar.gz",
        "334536e18d72bdceedbe324d149465a98795650dc709c8ea714f198e7a96dd56",
    )
    prover = tmp_path / "tlapm/bin/tlapm"
    assert (
        subprocess.check_output([prover, "--version"], text=True).strip() == "e4d66f4"
    )
    stdlib = Path(subprocess.check_output([prover, "--where"], text=True).strip())
    work = tmp_path / "models"
    modules(work)
    proofs = sorted((OWNER / "verification").glob("*.tlaps"))
    assert [file.stem for file in proofs] == list(PROOFS)
    for proof in proofs:
        target = work / (proof.stem + ".tla")
        assert not target.exists()
        shutil.copyfile(proof, target)
    check = tmp_path / "sany"
    shutil.copytree(work, check)
    for lib in stdlib.glob("*.tla"):
        assert not (check / lib.name).exists()
        shutil.copyfile(lib, check / lib.name)
    result = sany(tmp_path, [check / (name + ".tla") for name in PROOFS])
    assert result.returncode == 0, result.stdout
    assert not (work / ".tlacache").exists()
    for name in PROOFS:
        print("Checking", name, flush=True)
        subprocess.run(
            [prover, "--strict", "--threads", "2", "--stretch", "2", name + ".tla"],
            cwd=work,
            check=True,
        )


def test_scalar_proofs(tmp_path: Path) -> None:
    archive(
        tmp_path,
        "https://github.com/FStarLang/FStar/releases/download/v2026.11.22/fstar-v2026.11.22-Linux-x86_64.tar.gz",
        "124f97a631c3c436078ba99852a3fc854632853dd167ff84caf9879b3a3d0a8f",
    )
    fstar = tmp_path / "fstar/bin/fstar.exe"
    assert "commit=6e901139c6d8c01ba13d15429e0a0b14d12cb7dd" in subprocess.check_output(
        [fstar, "--version"], text=True
    )
    pal = tmp_path / "pal-csharp"
    source = (
        str(existing / "pal-csharp")
        if (existing := cache())
        else "https://github.com/FStarLang/pal-csharp.git"
    )
    subprocess.run(["git", "init", "-q", pal], check=True)
    subprocess.run(["git", "fetch", "--depth", "1", source, PAL], cwd=pal, check=True)
    subprocess.run(["git", "checkout", "--detach", PAL], cwd=pal, check=True)
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=pal, text=True
        ).strip()
        == PAL
    )
    subprocess.run(
        [
            "dotnet",
            "build",
            pal / "src/Pal.Tool/Pal.Tool.csproj",
            "-c",
            "Release",
            "-p:TargetFrameworks=net10.0",
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=pal, check=True)
    out = tmp_path / "pulse"
    subprocess.run(
        [
            "dotnet",
            pal / "src/Pal.Tool/bin/Release/net10.0/palcs.dll",
            "-o",
            out,
            OWNER / "src/Kernel/Transitions.cs",
        ],
        cwd=tmp_path,
        check=True,
    )
    assert "".join((out / "diagnostics.json").read_text().split()) == "[]"
    generated = sorted(out.glob("Func_*.fst"))
    assert [path.name for path in generated] == [
        "Func_Transitions_Account.fst",
        "Func_Transitions_Reserve.fst",
    ]
    for path in generated:
        body = path.read_text()
        assert not re.search(r"\b(admit|admit_smt_queries|assume|lax)\b", body)
        assert re.search(r"(?m)^[ \t]+ensures\s+pure\s+\(", body)
        subprocess.run(
            [fstar, "--include", pal / "pulse", "--include", out, path],
            cwd=tmp_path,
            check=True,
        )
