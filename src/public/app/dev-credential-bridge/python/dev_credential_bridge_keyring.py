"""Explicit Python keyring backend for the Dev Credential Bridge."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from keyring.backend import KeyringBackend
from keyring.compat import properties
from keyring.credentials import SimpleCredential
from keyring.errors import PasswordDeleteError, PasswordSetError

_HELPER = "DEV_CREDENTIAL_BRIDGE_KEYRING_EXE"
_USERNAME = "EntraToken"
_TIMEOUT_SECONDS = 40


class BridgeKeyring(KeyringBackend):
    """Delegate credential lookups to the explicitly selected native helper."""

    @properties.classproperty
    def priority(self) -> float:
        """Report the priority for explicit backend loading."""
        return 1.0

    def get_credential(
        self, service: str, username: str | None
    ) -> SimpleCredential | None:
        """Return the helper's authenticated HTTP username and password."""
        executable = Path(os.environ.get(_HELPER, ""))
        if (
            not executable.is_absolute()
            or (
                executable.suffix.lower() != ".exe"
                and not (
                    sys.platform == "linux" and executable.name == "keyring"
                )
            )
            or username not in (None, _USERNAME)
        ):
            return None

        arguments = [
            str(executable),
            "--mode=creds",
            "--output=json",
            "get",
            service,
        ]
        if username is not None:
            arguments.append(username)
        try:
            response = subprocess.run(  # noqa: S603  # Explicit operator-selected helper.
                arguments,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=_TIMEOUT_SECONDS,
                check=False,
            )
            if response.returncode != 0:
                return None
            credential = json.loads(response.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None

        if (
            not isinstance(credential, dict)
            or credential.keys() != {"username", "password"}
            or credential["username"] != _USERNAME
            or not isinstance(credential["password"], str)
            or not credential["password"]
            or not credential["password"].isascii()
            or not credential["password"].isprintable()
        ):
            return None
        return SimpleCredential(_USERNAME, credential["password"])

    def get_password(self, service: str, username: str) -> str | None:
        """Return only the password for the configured transport username."""
        credential = self.get_credential(service, username)
        return credential.password if credential is not None else None

    def set_password(self, service: str, username: str, password: str) -> None:
        """Reject attempts to write a password."""
        del service, username, password
        message = "Dev Credential Bridge delegates credential storage."
        raise PasswordSetError(message)

    def delete_password(self, service: str, username: str) -> None:
        """Reject attempts to delete a password."""
        del service, username
        message = "Dev Credential Bridge delegates credential removal."
        raise PasswordDeleteError(message)
