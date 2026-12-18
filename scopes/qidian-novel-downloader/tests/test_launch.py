"""QIDIAN-001: only exercise offline command parsing of the published app."""

import os
import subprocess
from pathlib import Path


def test_cli(tmp_path: Path) -> None:
    project = Path(__file__).resolve().parents[1] / "src/QidianNovelDownloader.csproj"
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
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "LOCALAPPDATA": str(tmp_path),
        "XDG_DATA_HOME": str(tmp_path),
    }
    app = [
        "dotnet",
        output / "qidian-novel-downloader.dll",
        "--config",
        tmp_path / "absent.json",
    ]
    help_text = subprocess.check_output(
        [*app, "--help"], cwd=tmp_path, env=env, text=True
    )
    assert "download" in help_text and "login" in help_text and "info" in help_text
    invalid = subprocess.run(
        [*app, "--unknown"], cwd=tmp_path, env=env, capture_output=True
    )
    assert invalid.returncode != 0
    assert not (tmp_path / "absent.json").exists()
