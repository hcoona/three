"""DOC-001: test the executable rather than an in-process command handler."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from repo.tests.tlc import expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(tmp_path: Path) -> list[str]:
    project = OWNER / "src/DocumentTranslatorCli.csproj"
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
    return ["dotnet", str(output / "document-translator.dll"), "translate"]


def test_cli(app: list[str], tmp_path: Path) -> None:
    help_text = subprocess.check_output([*app, "--help"], cwd=tmp_path, text=True)
    assert "--target-language" in help_text and "--markdown-mode" in help_text
    invalid = subprocess.run([*app, "--unknown"], cwd=tmp_path, capture_output=True)
    assert invalid.returncode == 2


@pytest.mark.tlc
def test_published_output(app: list[str], tmp_path: Path) -> None:
    """Compare the CLI and filesystem with the complete DOC-001 projection."""
    trace = tmp_path / "outcomes.txt"
    result = run_tlc(OWNER, tmp_path, "OutputOracle", "OutputOracle", trace=trace)
    expect_states(result, 26, branches=1)
    required = {
        (source, original, force)
        for source in ("protected", "invalid", "blocked")
        for original in ("absent", "previous")
        for force in (0, 1)
        if source != "blocked" or original == "absent"
    }

    for row in trace.read_text().splitlines():
        assert row.startswith("<<") and row.endswith(">>")
        source, original, force, code, visible = json.loads("[" + row[2:-2] + "]")
        key = source, original, force
        assert key in required, row
        required.remove(key)
        directory = tmp_path / f"{source}-{original}-{force}"
        directory.mkdir()
        exercise_output(app, directory, source, original, force, code, visible)
    assert not required


def exercise_output(
    app: list[str],
    directory: Path,
    source: str,
    original: str,
    force: int,
    code: int,
    visible: str,
) -> None:
    # A code-only document bypasses the translator, including on success.
    previous = b"previous contents"
    complete = b"\xef\xbb\xbf```text\r\nunchanged\r\n```\r\n"
    payload = b"\xff" if source == "invalid" else complete
    document = directory / "input.md"
    document.write_bytes(payload)
    target = directory / "out" / "translated.md"
    old_view = directory / "previous.md"
    if source == "blocked":
        target.parent.write_bytes(b"not a directory")
    elif original == "previous":
        target.parent.mkdir()
        target.write_bytes(previous)
        old_view.hardlink_to(target)

    # No inherited translator settings. Route any accidental service use
    # to a closed local proxy rather than to the endpoint in the example.
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith("AZURE_") and not k.upper().endswith("_PROXY")
    }
    env["HTTPS_PROXY"] = "http://127.0.0.1:1"
    result = subprocess.run(
        [
            *app,
            "--markdown-mode",
            "aware",
            "--input",
            document,
            "--output",
            target,
            "--target-language",
            "fr",
            "--auth-mode",
            "api-key",
            "--endpoint",
            "https://offline-fixture.cognitiveservices.azure.com",
            "--key",
            "synthetic-not-a-credential",
            *(["--force"] if force else []),
        ],
        cwd=directory,
        env=env,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == code, (directory.name, result.stderr)
    assert document.read_bytes() == payload
    if visible == "absent":
        assert not target.exists()
    else:
        assert (
            target.read_bytes() == {"previous": previous, "complete": complete}[visible]
        )
    if original == "previous":
        assert old_view.read_bytes() == previous, directory.name
    assert not list(directory.rglob("*.tmp"))
