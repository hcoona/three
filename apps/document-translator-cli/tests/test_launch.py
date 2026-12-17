"""DOC-001: test the executable rather than an in-process command handler."""

import subprocess
from pathlib import Path


def test_cli(tmp_path: Path) -> None:
    project = Path(__file__).resolve().parents[1] / "src/DocumentTranslatorCli.csproj"
    output = tmp_path / "published"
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
            output,
        ],
        check=True,
    )
    app = ["dotnet", output / "document-translator.dll", "translate"]
    help_text = subprocess.check_output([*app, "--help"], cwd=tmp_path, text=True)
    assert "--target-language" in help_text and "--markdown-mode" in help_text
    invalid = subprocess.run([*app, "--unknown"], cwd=tmp_path, capture_output=True)
    assert invalid.returncode == 2
