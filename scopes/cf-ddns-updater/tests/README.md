# Checking the DDNS updater

Use the [repository toolchain](../../../README.md#local-checks) in a
standalone Git clone. See the [Git reader limitation](../../../repo/verification/component-layout.md#git-derived-metadata).
On Linux x64 provide the .NET 11 NativeAOT prerequisites (Clang and
development libraries), a C compiler as `cc`, binutils and `dpkg-deb`.
The shared job must not skip the archive checks when tools are missing.

```sh
mise exec -- uv run --locked pytest scopes/cf-ddns-updater/tests
mise exec -- uv run --locked -m repo.scripts test-dotnet
```

For [DDNS-001](../docs/06-acceptance/update.md#ddns-001), pytest runs
TLC and checks the entire [case table](../verification/cycles.json).
The xUnit suite consumes that file from its build output and checks
every row. Keep fixtures and test projects outside the shipped payload.
Only the in-memory HTTP handlers supply replies. For
[DDNS-002](../docs/06-acceptance/update.md#ddns-002) use no credentials.
[DDNS-003](../docs/06-acceptance/update.md#ddns-003) uses temporary,
unsigned packages and a scrubbed launch. Never install these artifacts
or run their maintainer files. See the
[manual boundaries](../docs/06-acceptance/update.md#ddns-004).
