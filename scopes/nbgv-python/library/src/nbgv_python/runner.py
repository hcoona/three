# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Runtime helpers that execute the `nbgv` CLI and parse its output."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

from .command import ENV_COMMAND_OVERRIDE, discover_command
from .errors import (
    NbgvCommandError,
    NbgvDirectoryError,
    NbgvJsonError,
    NbgvLaunchError,
    NbgvNotFoundError,
)
from .models import GitVersion

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence


def _bind_executable(executable: str, base: Path, origin: str) -> str:
    path = Path(executable)
    if path.is_absolute():
        return str(path)
    if path.anchor:
        message = f"Use a fully qualified executable path for {origin}."
        raise ValueError(message)
    if any(sep and sep in executable for sep in (os.sep, os.altsep)):
        # Keep the named shim and preserve traversal through symlink parents.
        return str(base / path)
    match = shutil.which(executable)
    if match is None:
        raise NbgvNotFoundError(context=f"Selected {origin}: {executable!r}.")
    return str(Path.cwd() / match)


class NbgvRunner:
    """High-level wrapper responsible for invoking the `nbgv` CLI."""

    def __init__(
        self,
        command: str | Sequence[str] | None = None,
        *,
        command_base: Path | None = None,
    ) -> None:
        """Initialize the runner with an optional command override."""
        caller = Path.cwd()
        if command is not None:
            self._origin = "explicit command"
        elif os.environ.get(ENV_COMMAND_OVERRIDE):
            self._origin = ENV_COMMAND_OVERRIDE
        else:
            self._origin = "automatic discovery"

        def find_absolute(name: str) -> str | None:
            match = shutil.which(name)
            return str(caller / match) if match else None

        executable, *arguments = discover_command(command, which=find_absolute)
        base = (
            caller / command_base
            if command is not None and command_base
            else caller
        )
        self._command = (
            _bind_executable(executable, base, self._origin),
            *arguments,
        )

    @property
    def command(self) -> tuple[str, ...]:
        """Return the resolved base command tokens."""
        return self._command

    def run(
        self,
        args: Sequence[str],
        *,
        cwd: Path | str | None = None,
        capture_output: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        """Execute `nbgv` with *args* and return the completed process."""
        return self._execute(
            args, cwd=self._directory(cwd), capture_output=capture_output
        )

    def get_version(self, project_dir: Path | str = ".") -> GitVersion:
        """Return version metadata for *project_dir*."""
        project_path = self._directory(project_dir, project=True)
        args = (
            "get-version",
            "--format",
            "json",
            "--project",
            str(project_path),
        )
        process = self._execute(
            args,
            cwd=project_path,
            capture_output=True,
            operation="retrieve version",
        )
        if process.stdout is None:  # pragma: no cover
            msg = "stdout is None"
            raise RuntimeError(msg)
        try:
            payload = json.loads(process.stdout)
        except json.JSONDecodeError as exc:
            message = "Failed to parse JSON emitted by 'nbgv get-version'"
            raise NbgvJsonError(message, process.stdout) from exc
        if not isinstance(payload, dict):
            message = "Expected a JSON object from 'nbgv get-version'"
            raise NbgvJsonError(message, process.stdout)
        return GitVersion.from_payload(payload)

    def forward(
        self,
        args: Iterable[str] | None = None,
        *,
        cwd: Path | str | None = None,
    ) -> int:
        """Forward arguments directly to `nbgv` without capturing output.

        Raises:
            NbgvCommandError: When the underlying CLI exits with a
            non-zero code.
        """
        iterable = tuple(args or ())
        process = self.run(iterable, cwd=cwd, capture_output=False)
        return process.returncode

    def _directory(
        self, value: Path | str | None, *, project: bool = False
    ) -> Path | None:
        if value is None:
            return None
        try:
            path = Path(value)
            if project:
                path = path.expanduser()
            path = path.resolve(strict=True)
            if path.is_dir():
                return path
        except (OSError, RuntimeError) as exc:
            message = (
                f"Cannot open directory {str(value)!r} for {self._origin}."
            )
            raise NbgvDirectoryError(message) from exc
        message = f"Expected a directory for {self._origin}: {path}"
        raise NbgvDirectoryError(message)

    def _execute(
        self,
        args: Sequence[str],
        *,
        cwd: Path | None,
        capture_output: bool,
        operation: str = "run command",
    ) -> subprocess.CompletedProcess[str]:
        """Run the command and raise `NbgvCommandError` on failure."""
        full_command = (*self._command, *args)
        launcher = self._command[0]
        context = (
            f"Cannot {operation} using {self._origin} ({launcher!r}) "
            f"in {str(cwd or Path.cwd())!r}"
        )
        try:
            return subprocess.run(  # noqa: S603 (intentional invocation)
                full_command,
                cwd=cwd,
                check=True,
                capture_output=capture_output,
                text=True,
            )
        except subprocess.CalledProcessError as exc:
            stdout = exc.stdout if capture_output else None
            stderr = exc.stderr if capture_output else None
            if self._command[1:4] == ("tool", "run", "nbgv"):
                context += (
                    ". Check the child directory SDK, manifest and tool restore"
                )
            if capture_output:
                context += ". Inspect captured stderr for details"
            raise NbgvCommandError(
                full_command, exc.returncode, stdout, stderr, context
            ) from exc
        except OSError as exc:
            if cwd is not None and (
                exc.filename == str(cwd) or not cwd.is_dir()
            ):
                raise NbgvDirectoryError(context) from exc
            if (
                isinstance(exc, FileNotFoundError)
                and not Path(launcher).exists()
            ):
                raise NbgvNotFoundError(context=context) from exc
            message = f"{context}: {exc.strerror}"
            raise NbgvLaunchError(message) from exc


__all__ = [
    "NbgvRunner",
]
