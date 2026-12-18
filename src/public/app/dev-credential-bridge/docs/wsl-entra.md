# Run native Bridge adapters in WSL 2 with Windows Entra CLI

Use a trusted WSL 2 x64 distribution on Windows 11 x64 with the standard
WSL 2 kernel, enabled Windows interop and default drive mounts under
`/mnt`. Use a Windows Entra CLI installation you control. Windows owns
WAM sign-in, renewal, the client profile and reusable state. The WSL
process and its selected clients receive short-lived access tokens.
Use this only when you trust both environments and the selected tools.

In the [WSL verification run](https://github.com/hcoona/three/pull/2446),
the work and personal Git reads and the work account's NuGet, pip, uv,
npm and pnpm reads succeeded with existing WAM sessions. The upload
and publish checks used synthetic credentials with loopback receivers.

## Build and configure

From the repository root in WSL, use the SDK pinned in `global.json`.
Install the Native AOT build prerequisites (Clang and the zlib development
package on Ubuntu). Use a fresh output directory.

```bash
bridge="$PWD/src/public/app/dev-credential-bridge"
bin="$PWD/artifacts/wsl-bridge"
for project in DevCredentialBridge CredentialProvider.DevCredentialBridge DevCredentialBridge.Keyring DevCredentialBridge.Run
do
    dotnet publish "$bridge/$project/$project.csproj" -c Release -r linux-x64 \
        -p:RestoreLockedMode=true -o "$bin/$project" || exit 1
done
plugin="$bin/CredentialProvider.DevCredentialBridge"
mv "$plugin/CredentialProvider.DevCredentialBridge" "$plugin/nuget-plugin-dev-credential-bridge"
export DEV_CREDENTIAL_BRIDGE_CONFIG="$HOME/.config/DevCredentialBridge/config.json"
```

Create the parent directory and file privately, with modes 700 and 600
respectively. The default uses the user application configuration directory
(`$XDG_CONFIG_HOME` or `~/.config`). Use an absolute Linux path for
`DEV_CREDENTIAL_BRIDGE_CONFIG` or Git's `--config`. Keep **both** the CLI and
profile in the existing version 1 Windows drive-path syntax. For example,
`C:\Tools\Entra\entra-auth-unofficial.exe` is launched directly as
`/mnt/c/Tools/Entra/entra-auth-unofficial.exe`. Use a simple path without
relative segments. The profile argument passes unchanged to Windows.

Start with the [example configuration](windows-bundle.md#setup). Replace the
example paths, accounts, [tenant selectors](windows-bundle.md#tenant-selection)
and sources with your own. The verification above used exact UUIDs. Keep each
operation bound to exactly one identity. A missing Windows session requires
separate sign-in on the host. Even when a client permits a prompt, the WSL
route requests silent acquisition only. It never switches providers.

## Select a client

Run each example in a fresh trusted session with only the intended sources.
Keep other credential helpers, tracing and fallback sources disabled. From
the repository root, set these paths in each new shell before running the
client from its working directory:

```bash
bridge="$PWD/src/public/app/dev-credential-bridge"
bin="$PWD/artifacts/wsl-bridge"
export DEV_CREDENTIAL_BRIDGE_CONFIG="$HOME/.config/DevCredentialBridge/config.json"
```

- **Git** uses the [Azure Repos binding](git-entra-windows.md). Git must
  support the authtype capability and include the repository path.

    ```bash
    PATH="$bin/DevCredentialBridge:$PATH" GIT_TERMINAL_PROMPT=0 \
        git -c credential.helper= -c credential.helper=devcred-bridge \
        -c credential.useHttpPath=true ls-remote "$origin" HEAD
    ```

- **NuGet** uses the [exact v3 index](nuget-entra-windows.md). Select the
  native executable for the Linux SDK. Run different accounts on the same host
  in separate restores. The source-authentication protocol also applies to
  push requests.

    ```bash
    env -u NUGET_NETCORE_PLUGIN_PATHS \
        NUGET_PLUGIN_PATHS="$bin/CredentialProvider.DevCredentialBridge/nuget-plugin-dev-credential-bridge" \
        dotnet restore --configfile "$config"
    ```

- **pip and uv** use the [Python index binding](python-entra-windows.md).
  Set `index` to the exact URL and `uv_index` to the same URL with the
  nonsecret username `EntraToken@`. Only add the helper to PATH for that
  command. For Twine use a separate upload binding and the Python backend
  in an environment with keyring installed.

    ```bash
    helper="$bin/DevCredentialBridge.Keyring"
    PATH="$helper:$PATH" python -m pip install --no-input --keyring-provider subprocess --index-url "$index" "$package"
    PATH="$helper:$PATH" uv pip install --keyring-provider subprocess --index-url "$uv_index" "$package"
    export DEV_CREDENTIAL_BRIDGE_KEYRING_EXE="$helper/keyring"
    export PYTHONPATH="$bridge/python"
    export PYTHON_KEYRING_BACKEND=dev_credential_bridge_keyring.BridgeKeyring
    ```

- **npm and pnpm** use a [named registry](npm-entra-windows.md). Select
  an absolute executable Linux ELF path, for example Node with npm's CLI
  script or the standalone pnpm binary. The trusted child and its
  descendants can read the scoped token variables. Avoid shell wrappers
  that discard environment keys containing URL punctuation.

    ```bash
    runner="$bin/DevCredentialBridge.Run/dev-credential-bridge"
    "$runner" run --binding team-packages -- "$node" "$npm_cli_js" ci --ignore-scripts
    "$runner" run --binding team-packages -- "$pnpm_binary" install --ignore-scripts
    ```

Cross-host cancellation closes the lifetime pipe and bounds the local wait.
Linux process termination alone cannot prove Windows exit. Do not terminate
a shared broker. This source setup covers neither native Linux authentication
nor a published Linux bundle. See the [interop model](models/README.md)
and the [scoped verification protocol](wsl-verification.md).

## Troubleshoot a failed read

If a personal account signs in but Git rejects access, check which
[Microsoft Entra directory the Azure DevOps organization uses](https://learn.microsoft.com/en-us/azure/devops/organizations/accounts/connect-organization-to-azure-ad?view=azure-devops).
For that organization's existing Git binding, set `tenantId` to the
confirmed **resource directory GUID** and keep the same full email and
Profile. Replace the selector in that binding. Adding a second binding
for the same organization and email would leave the choice ambiguous.
`common` permits a different result tenant, even after successful silent
sign-in. The Bridge does not read a tenant from other Git helpers or
retry under another identity.

To verify a package read, use the same source spelling in the binding
and client, a fresh cache, and one exact version from the lockfile.
For NuGet use `dotnet restore --locked-mode` and compare the package
content hash with the lockfile. A signed archive's whole-file SHA-512
can differ. For npm, compare the tarball produced by
`npm pack --ignore-scripts` with the locked integrity value. For pnpm,
use `install --frozen-lockfile --ignore-scripts` and check the installed
package and version. See the [diagnostic results](wsl-verification.md#diagnostic-results)
for the tested selectors and controls.
