# Local publisher tests

Use an ordinary Linux x64 account with the repository's locked .NET 11,
Python and [TLC tools](../../../repo/verification/README.md), plus
`apt-get`, `apt-cache`, `dpkg`, `dpkg-query`, `dpkg-deb`, `gpg`, `gpgv`
and `gpgconf`. Use a dedicated clone with normal Git paths for the
versioning task. From its root:

```sh
mise exec -- uv run --locked pytest scopes/apt-repository-publisher/tests
mise exec -- dotnet test --project scopes/apt-repository-publisher/tests/AptRepositoryPublisher.Tests/AptRepositoryPublisher.Tests.csproj -c Release -p:RestoreLockedMode=true
```

Use both: pytest runs the [model checks](test_apt_models.py) and
[published command](test_apt_cli.py). MSTest exercises the production SDK
with an [in-memory transport](AptRepositoryPublisher.Tests/ConditionalBucket.cs),
synthetic packages and [fresh signing homes](AptRepositoryPublisher.Tests/NativeRepository.cs).
Do not parallelize tests sharing the process environment. The
[APT client](AptRepositoryPublisher.Tests/AptClientTests.cs) uses a file
source, private APT state, keyring and unprivileged dpkg root. Only
synthetic marker packages are installed there, never system packages
or service scripts. No live service or release environment is needed.

For the [history check](../docs/05-design/publishing.md#six-call-projection),
inspect the observed events in the native report. Do not replace the
expected table to accommodate a new output without reviewing the contract,
the actual observation and its negative controls.
