"""APT-006: exercise only usage paths of an isolated published .NET payload."""

import os
import subprocess
from pathlib import Path


def test_published_usage(tmp_path: Path) -> None:
    project = Path(__file__).resolve().parents[1] / "src/AptRepositoryPublisher.csproj"
    package = tmp_path / "app"
    subprocess.run(
        [
            "dotnet",
            "publish",
            project,
            "-c",
            "Release",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            tmp_path / "build",
            "-o",
            package,
        ],
        check=True,
    )
    env = {"HOME": str(tmp_path), "PATH": os.environ["PATH"]}
    app = ["dotnet", package / "AptRepositoryPublisher.dll"]
    for name in ("AWSSDK.S3", "AWSSDK.Core"):
        assert (package / f"{name}.dll").is_file()

    def invoke(*args: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [*app, *args],
            cwd=tmp_path,
            stdin=subprocess.DEVNULL,
            env=env,
            capture_output=True,
            timeout=30,
        )

    help_text = invoke("--help")
    assert help_text.returncode == 0 and not help_text.stderr
    for token in (
        b"publish",
        b"--endpoint",
        b"--keyring",
        b"--timeout-seconds",
        b"FILE.deb",
    ):
        assert token in help_text.stdout
    for args in (("-h",), ("publish", "--help")):
        result = invoke(*args)
        assert result.returncode == 0 and not result.stderr
        assert result.stdout == help_text.stdout
    missing = invoke()
    assert missing.returncode == 1 and not missing.stdout
    assert missing.stderr == help_text.stdout
