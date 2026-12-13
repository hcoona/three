"""Test keyring discovery and the native helper's credential boundary."""

from __future__ import annotations

import json
import subprocess
import sys
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from keyring.core import load_keyring

if TYPE_CHECKING:
    from pathlib import Path

_SERVICE = "https://pkgs.dev.azure.com/sample/_packaging/feed/pypi/upload/"
_USERNAME = "EntraToken"
_PASSWORD = "synthetic-token"  # noqa: S105


@pytest.mark.parametrize(
    ("username", "exit_code"),
    [(None, 0), (_USERNAME, 0), (_USERNAME, 1)],
    ids=["discover-username", "explicit-username", "unconfirmed-result"],
)
def test_configured_backend_uses_the_native_get_protocol(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    username: str | None,
    exit_code: int,
) -> None:
    """Load the bundled class and accept only a successful helper result."""
    helper = tmp_path / (
        "keyring" if sys.platform == "linux" else "keyring.exe"
    )
    monkeypatch.setenv("DEV_CREDENTIAL_BRIDGE_KEYRING_EXE", str(helper))
    backend = load_keyring("dev_credential_bridge_keyring.BridgeKeyring")
    args = [str(helper), "--mode=creds", "--output=json", "get", _SERVICE]
    if username is not None:
        args.append(username)
    reply = json.dumps({"username": _USERNAME, "password": _PASSWORD}).encode()
    with patch(
        "dev_credential_bridge_keyring.subprocess.run",
        return_value=subprocess.CompletedProcess(args, exit_code, reply),
    ) as run:
        credential = backend.get_credential(_SERVICE, username)
    run.assert_called_once_with(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=40,
        check=False,
    )
    if exit_code == 0:
        assert credential is not None
        assert (credential.username, credential.password) == (
            _USERNAME,
            _PASSWORD,
        )
    else:
        assert credential is None
