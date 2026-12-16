# Windows Python package authentication

The Windows x64 keyring helper obtains an Azure DevOps access token from the
Unofficial Entra CLI. A binding names the full Azure Artifacts Python index
or upload URL, account, tenant and Client Profile. The helper uses a unique
matching binding and returns the access token as the HTTP Basic password.
The transport username is `EntraToken`. The account email comes from the
operator's binding.

The `pypi/simple/` index and `pypi/upload/` repository require separate
bindings. A hostname alone supplies no credential. The Python keyring
requests carry no permission to open a login dialog. The helper always
requests silent acquisition. A developer can sign in separately with the
chosen Entra CLI and Client Profile. The helper requires a Windows stdout
pipe for its response. With a console or direct file redirection it declines
before requesting a credential.

## Select an index for pip and uv

Extract the Windows bundle and put its `libexec/keyring` directory first on the
PATH only while running the selected pip or uv command. Ensure the selected
`keyring.exe` belongs to the bundle. Use the Bridge's usual local configuration
or set `DEV_CREDENTIAL_BRIDGE_CONFIG` to a fully qualified config file path
for the session. Add a `pythonBindings` array to the Bridge config.

```json
{
    "version": 1,
    "entraExecutable": "C:\\Tools\\Entra CLI\\entra-auth-unofficial.exe",
    "bindings": [],
    "pythonBindings": [
        {
            "source": "https://pkgs.dev.azure.com/example-team/_packaging/dev/pypi/simple/",
            "accountEmail": "developer@example.test",
            "tenantId": "11111111-2222-3333-4444-555555555555",
            "profile": "C:\\Tools\\Entra CLI\\profiles\\developer.json"
        }
    ]
}
```

If the same endpoint has multiple bound identities, set
`DEV_CREDENTIAL_BRIDGE_PYTHON_ACCOUNT` to the selected email. Activate the
target Python virtual environment. Set only the nonsecret transport username
in the index URL for uv.

```powershell
$bundle = 'C:\Tools\DevCredentialBridge'
$savedPath = $env:PATH
$index = 'https://pkgs.dev.azure.com/example-team/_packaging/dev/pypi/simple/'
$uvIndex = 'https://EntraToken@pkgs.dev.azure.com/example-team/_packaging/dev/pypi/simple/'
try {
    $env:PATH = "$bundle\libexec\keyring;$savedPath"
    python -m pip install --no-input --keyring-provider subprocess --index-url $index Sample.Package
    uv pip install --keyring-provider subprocess --index-url $uvIndex Sample.Package
} finally {
    $env:PATH = $savedPath
}
```

pip 26.3 requests a JSON username and password. uv 0.13.10 uses the password
form with a username. Both can attempt a host-only lookup after an exact-URI
miss. Those lookups receive no credential. The clients can keep credentials
for a network location during a command. Use a fresh invocation with trusted
effective sources and the intended identity when sources on the same host
require different accounts. A match in the helper describes a lookup that
actually reached the helper.
[pip authentication source](https://github.com/pypa/pip/blob/26.3/src/pip/_internal/network/auth.py)
and [uv authentication](https://docs.astral.sh/uv/concepts/authentication/http/).

## Select an upload repository for Twine

Add a separate `pythonBindings` entry for the exact Azure Artifacts upload
URL and a publishing account. Activate the bundle's Python backend in the
environment that runs Twine. The backend sends lookups to the same native
helper. Twine uses the credential to authenticate its upload. Azure
Artifacts decides whether the account has publishing permission.

```powershell
$env:PYTHONPATH = Join-Path $bundle 'share/python'
$env:PYTHON_KEYRING_BACKEND = 'dev_credential_bridge_keyring.BridgeKeyring'
$env:DEV_CREDENTIAL_BRIDGE_KEYRING_EXE = Join-Path $bundle 'libexec\keyring\keyring.exe'
$upload = 'https://pkgs.dev.azure.com/example-team/_packaging/dev/pypi/upload/'
python -m twine upload --non-interactive --username EntraToken --repository-url $upload .\dist\sample.whl
```

Use a fresh session and an upload endpoint designated for testing when
verifying the Bridge against Azure Artifacts. The noninteractive option also
prevents Twine from prompting for a password if the helper declines.
[Twine credential configuration](https://twine.readthedocs.io/en/stable/#twine-upload).

## Model and evidence

[PythonEntraRequest](models/PythonEntraRequest.tla) refines the Bridge provider
and public contracts. The normalized service selects the index or upload
operation. The optional HTTP username and operator account selector are
separate inputs. Material from a provider frame remains pending until the
complete response, process exit, tenant, account and silent mode agree with
the selected call. The result contains a credential only for the selected
route. The model represents the output kind before acquisition. The Windows
apphost tests exercise actual writes to open and closed pipes and refusal of
file output. Byte-level parsing, subprocess formatting and client state need
runtime checks.

The normal TLC configuration exhausts 616 distinct states. The host-only
binding, unconfirmed exit and unrestricted output mutations violate their
checks. The publish witness reaches a silent delivery for the separately
selected upload binding.

Windows apphost tests exercise the stdout boundary with a synthetic provider.
An open pipe receives the credential frame. A closed reader produces a
credential miss. Redirecting stdout directly to a file leaves it empty and
does not start the provider.

On Windows 11 x64 with portable CPython 3.14.10, pip 26.3 and uv 0.13.10
downloaded and installed a synthetic wheel. Twine 7.0.0 uploaded the same
wheel through the Python import backend. An exact-URL test relay showed
the native helper the configured Azure-shaped source. The receiver checked
the expected Basic credential and complete wheel bytes on loopback. The
observed Entra calls selected the install profile for pip and uv and the
separate upload profile for Twine. The credential provider was synthetic.

In a real Windows 11 x64 read, pip 26.3 was configured to use the extracted
keyring helper and downloaded one locked wheel from the selected private
Azure Artifacts index. The download completed silently and matched the
lockfile's SHA-256 digest.
This evidence covers the selected index and pip read. The uv and Twine
observations above use the synthetic receiver.
[Read-only acceptance receipt](https://github.com/hcoona/three/pull/2312)
