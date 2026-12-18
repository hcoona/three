"""Exercise an extracted Bridge in a disposable Windows environment."""

import importlib
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

TENANT = "11111111-2222-3333-4444-555555555555"
ACCOUNT = "probe@example.invalid"
FEED = "https://pkgs.dev.azure.com/example/project/_packaging/test/"
INDEX = FEED + "pypi/simple/"
NUGET = FEED + "nuget/v3/index.json"
REGISTRY = FEED + "npm/registry/"
SAMPLE = "synthetic.test.only"


def require(condition: bool, message: str) -> None:  # noqa: FBT001
    """Fail without including any protocol content in diagnostics."""
    if not condition:
        raise RuntimeError(message)


def configure() -> None:
    """Use the disposable venv interpreter as a synthetic protocol provider."""
    profile = Path.cwd() / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    identity = {
        "tenantId": TENANT,
        "accountEmail": ACCOUNT,
        "profile": str(profile),
    }
    config = Path.cwd() / "config.json"
    config.write_text(
        json.dumps(
            {
                "version": 1,
                "entraExecutable": sys.executable,
                "bindings": [],
                "nugetBindings": [dict(identity, source=NUGET)],
                "pythonBindings": [dict(identity, source=INDEX)],
                "npmBindings": [
                    dict(identity, name="probe", registry=REGISTRY)
                ],
            }
        ),
        encoding="utf-8",
    )
    os.environ["DEV_CREDENTIAL_BRIDGE_CONFIG"] = str(config)
    frame = json.dumps(
        {
            "protocol": 1,
            "outcome": "success",
            "accessToken": SAMPLE,
            "tokenType": "Bearer",
            "expiresOn": (
                datetime.now(UTC) + timedelta(minutes=10)
            ).isoformat(),
            "accountEmail": ACCOUNT,
            "tenantId": TENANT,
            "authority": f"https://login.microsoftonline.com/{TENANT}",
            "scopes": ["499b84ac-1321-427f-aa17-267ca6975798/.default"],
            "mechanism": "wam",
            "interaction": "silent",
            "warnings": [],
        }
    )
    # Bridge runs the provider in its own directory with 'authenticate' first.
    interpreter = Path(sys.executable)
    require(
        sys.prefix != sys.base_prefix, "A fresh virtual environment is required"
    )
    with (interpreter.parent / "authenticate").open(
        "x", encoding="utf-8"
    ) as script:
        script.write(
            "import sys\n"
            f"sys.stdout.buffer.write({frame.encode()!r} + b'\\n')\n"
        )


def check_plugin(plugin: Path) -> None:
    """Complete both halves of the NuGet handshake before requesting claims."""
    with subprocess.Popen(  # noqa: S603 - extracted native plugin
        [plugin, "-Plugin"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            incoming, outgoing = process.stdout, process.stdin
            if incoming is None or outgoing is None:
                message = "Missing plugin pipes"
                raise RuntimeError(message)

            def send(**fields: object) -> None:
                outgoing.write(json.dumps(fields) + "\n")
                outgoing.flush()

            request = json.loads(incoming.readline())
            version = "2.0.0"
            require(
                request["Method"] == "Handshake"
                and request["Type"] == "Request"
                and request["Payload"]["ProtocolVersion"] == version,
                "Unexpected plugin handshake",
            )
            send(
                RequestId="client",
                Type="Request",
                Method="Handshake",
                Payload={
                    "ProtocolVersion": version,
                    "MinimumProtocolVersion": version,
                },
            )
            response = {"ResponseCode": "Success", "ProtocolVersion": version}
            send(
                RequestId=request["RequestId"],
                Type="Response",
                Method="Handshake",
                Payload=response,
            )
            require(
                json.loads(incoming.readline())
                == {
                    "RequestId": "client",
                    "Type": "Response",
                    "Method": "Handshake",
                    "Payload": response,
                },
                "Handshake rejected",
            )
            send(
                RequestId="claims",
                Type="Request",
                Method="GetOperationClaims",
                Payload={},
            )
            require(
                json.loads(incoming.readline())
                == {
                    "RequestId": "claims",
                    "Type": "Response",
                    "Method": "GetOperationClaims",
                    "Payload": {"Claims": ["Authentication"]},
                },
                "Authentication unavailable",
            )
            for request_id, uri in (
                ("unbound", NUGET.replace("/test/", "/sibling/")),
                ("bound", NUGET),
            ):
                send(
                    RequestId=request_id,
                    Type="Request",
                    Method="GetAuthenticationCredentials",
                    Payload={
                        "Uri": uri,
                        "IsRetry": False,
                        "IsNonInteractive": True,
                        "CanShowDialog": False,
                    },
                )
                reply = json.loads(incoming.readline())
                while reply["Type"] == "Progress":
                    reply = json.loads(incoming.readline())
                require(
                    reply["Type"] == "Response"
                    and reply["RequestId"] == request_id
                    and reply["Method"] == "GetAuthenticationCredentials",
                    "Unexpected credential response",
                )
                payload = reply["Payload"]
                if request_id == "bound":
                    require(
                        payload["ResponseCode"] == "Success"
                        and payload["Username"] == "EntraToken"
                        and payload["Password"] == SAMPLE
                        and payload["AuthenticationTypes"] == ["Basic"],
                        "Synthetic feed credential unavailable",
                    )
                else:
                    require(
                        payload["ResponseCode"] == "NotFound"
                        and not payload.get("Username")
                        and not payload.get("Password"),
                        "Unbound feed not declined",
                    )
            send(RequestId="close", Type="Request", Method="Close")
            require(process.wait(timeout=15) == 0, "Plugin failed to close")
        finally:
            if process.poll() is None:
                process.kill()


def check_python(root: Path) -> None:
    """Resolve the packaged backend and its private keyring command."""
    modules = root / "share/python"
    helper = root / "libexec/keyring/keyring.exe"
    os.environ["DEV_CREDENTIAL_BRIDGE_KEYRING_EXE"] = str(helper)
    sys.path.insert(0, str(modules))
    backend = importlib.import_module("dev_credential_bridge_keyring")
    require(
        backend.__file__ is not None
        and Path(backend.__file__).parent == modules
        and backend.BridgeKeyring().get_password(INDEX, "EntraToken") == SAMPLE,
        "Extracted Python backend failed",
    )
    private_path = str(helper.parent) + os.pathsep + os.environ["PATH"]
    require(
        Path(shutil.which("keyring", path=private_path) or "") == helper,
        "Private keyring command unavailable",
    )


def main() -> None:
    """Run each check outside the checkout with only bin on the public PATH."""
    root = Path(sys.argv[1])
    git = shutil.which("git")
    if not git:
        message = "Git is required"
        raise RuntimeError(message)
    commands = root / "bin"
    os.environ["PATH"] = os.pathsep.join(
        [str(commands), str(Path(os.environ["SYSTEMROOT"]) / "System32")],
    )
    configure()
    helper = subprocess.run(  # noqa: S603 - Git resolves the extracted helper
        [git, "credential-devcred-bridge", "capability"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    require(
        helper.stdout.splitlines() == ["version 0", "capability authtype"],
        "Git helper discovery failed",
    )
    check_plugin(root / "libexec/nuget/nuget-plugin-dev-credential-bridge.exe")
    check_python(root)
    child = """import os, sys
scope = sys.argv[1].removeprefix('https:').removesuffix('registry/')
keys = [f'{client}_config_{scope}{path}:_authToken'
        for client in ('npm', 'pnpm') for path in ('', 'registry/')]
sys.exit(37 if all(os.getenv(k) == 'synthetic.test.only' for k in keys) else 1)
"""
    result = subprocess.run(  # noqa: S603 - absolute paths in owned scratch
        [
            commands / "dev-credential-bridge.exe",
            "run",
            "--binding",
            "probe",
            "--",
            sys.executable,
            "-I",
            "-c",
            child,
            REGISTRY,
        ],
        timeout=45,
        check=False,
    )
    expected_exit = 37
    require(result.returncode == expected_exit, "Wrapper child contract failed")


if __name__ == "__main__":
    main()
