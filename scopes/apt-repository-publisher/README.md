# Append-only APT repository publisher

A publisher adds DEBs to a suite while readers continue to install from a
previously fetched, signed `InRelease`. The design question is whether a
publisher can crash, retry or race another publisher without losing a committed
package or breaking an older By-Hash view. The specifications model this part
of [issue #2299](https://github.com/hcoona/three/issues/2299).

The .NET 11 publisher implements the origin protocol for Cloudflare R2. See
the [operator guide](docs/07-operations/operations.md) for the CLI, signing, cache policy,
APT source configuration and the upstream release workflow. This private
application does not activate that workflow in this checkout.

## Implementation and client checks

The first storage backend uses the AWS SDK for .NET to send signed S3
requests to Cloudflare R2. The reader needs a trusted OpenPGP key and APT
with By-Hash enabled. The [upstream client observations](https://github.com/hcoona/three/blob/5fb7d9449af0724519c48e3fdae9eff516b37cb3/src/private/app/apt-repository-publisher/README.md#implementation-and-client-checks)
below describe earlier environments, not a qualification of this branch:

| Distribution       | APT   | Observed behavior                                                                                                                                                               |
| ------------------ | ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Debian 13 (trixie) | 3.0.4 | Fetched signed releases and By-Hash indexes over HTTP, installed a first version, upgraded it, and installed native amd64 and foreign arm64 packages.                           |
| Ubuntu 24.04       | 2.8.4 | Completed the same HTTP update, install and upgrade sequence. Both clients followed the signed `Acquire-By-Hash: yes` using their defaults and also worked with By-Hash forced. |
| Ubuntu 26.04.1     | 3.2.1 | Installed from a cached index after the publisher switched releases, refreshed, and upgraded with a dependency in another component using an isolated local APT repository.     |

The HTTP runs used disposable Debian and Ubuntu roots, a loopback S3 origin,
and a temporary signing key. The origin checked SigV4 and write preconditions.
The [test project](tests/AptRepositoryPublisher.Tests/AptRepositoryPublisher.Tests.csproj)
also checks the production HTTPS request shape through an in-memory transport,
interleaves competing publishers and injects ambiguous write outcomes.
The [first R2 release](https://github.com/hcoona/three/blob/5fb7d9449af0724519c48e3fdae9eff516b37cb3/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release.md#first-release-results)
records conditional writes on synthetic objects, cache behavior at the
sampled edge and public readback of the signed production repository.

With the [test prerequisites](tests/README.md), run from the repository
root as an ordinary Linux user:

```sh
mise exec -- dotnet test --project scopes/apt-repository-publisher/tests/AptRepositoryPublisher.Tests/AptRepositoryPublisher.Tests.csproj \
  -c Release -p:RestoreLockedMode=true
```

See the [engineering guide](docs/README.md) for the contract, assumptions,
[publication models](verification/README.md) and failure controls.
