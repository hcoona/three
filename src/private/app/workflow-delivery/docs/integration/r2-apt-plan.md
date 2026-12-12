# R2 APT release integration plan

This is the implementation plan for the [cf-ddns-updater hosting work](https://github.com/hcoona/three/issues/1841)
and the [append-only publisher](https://github.com/hcoona/three/issues/2299).
This plan does not authorize cloud configuration, credential access, a live
experiment or a release. The source route is not evidence of a deployed feed.

## Release journey

The Official request prepares the existing three qualified amd64 originals for
`trixie`, `noble` and `resolute`. Each output retains its suite-specific Debian
version and hash. The first live request must use a stable upstream version
newer than 1.1.0: that earlier version was already published, and this source
route does not assert that a rebuild reproduces those earlier originals. An
unprivileged observer reads `InRelease` from
`https://apt.shuaizhang.cc/`, verifies it against the reviewed public key,
and checks the signed sizes and SHA-256 digests of both `Packages` and
`Packages.gz` fetched through their By-Hash URLs. It verifies the gzip member
and requires its bounded decompression to match the plain index. It then
compares the matching entry and the downloaded DEB's size and SHA-256 with the
qualified original. Invalid signatures,
incomplete metadata, unreadable indexes and failed downloads are unknown, not
absence or success. A missing suite pointer may represent a new suite; the
publisher still checks authenticated origin state before a conditional write.

The protected publisher re-observes the reviewed set, sends only still-needed
originals to their respective suites and stops after failure or an ambiguous
invocation. The existing append-only publisher owns origin verification,
immutable objects, conditional writes and reconciliation within one native
invocation. One successful suite is not an atomic commit of the other suites.
A publisher receipt retains its termination and exit code but discards native
output that might contain sensitive data, so it may not identify the cause of a
failure. Re-observe the public state and follow an authorized recovery procedure
before deciding whether to issue a new request.
A separate unprivileged verifier repeats the public signed-index and actual
DEB readback for every output, including after a partial or uncertain write.
Completion follows the existing exact-served-byte Release contract. A fresh
authorized request is the recovery boundary.

## Signing and trust

The owner's Azure Key Vault is the intended durable store for a dedicated
OpenPGP repository signing secret. The exact vault, identity, role and secret
configuration are deployment inputs, not public repository data. GitHub's
protected publisher job should use a scoped federated Azure identity rather
than a long-lived Azure client secret. It must load credentials only after
trusted publisher code and the qualified originals have been prepared, and
remove temporary key and authentication material on exit. R2 credentials
must be limited to the selected repository bucket.

The independently distributed public key and its complete fingerprint bind
both the observer and consumer setup; a key exported from the secret fetched
at publish time alone is not an independent trust anchor. The final route
must fail closed if the configured signing identity does not match that
reviewed key. Key rotation and loss or compromise recovery need an operator
procedure before live acceptance. Provisioning and checking the vault, R2
bucket, public hostname, cache rules, identities and secrets require a
separate accepted effect-bounded authorization.

## Workflow configuration

The [APT caller](../../../../../../.github/workflows/workflow-delivery-v3-r2-apt-release.yml)
prepares the control and publisher from the selected source revision before
the product executes. It retains those binaries, the reviewed public keyring,
fingerprint, target binding and qualified originals as run artifacts. Pull
request runs exercise the R2 boundary tests on Linux and qualify the originals
without a hosted read. A dispatch also
reads the configured public repository; it must not run until the separate
external-effects authorization covers that read.

The repository variables `APT_SIGNING_PUBLIC_KEY` (armored public key),
`APT_SIGNING_FINGERPRINT`, `APT_R2_ACCOUNT_ID`, `APT_R2_BUCKET` and
`APT_R2_BROKER_ORIGIN` are inputs
to preparation. The fingerprint and a digest binding the account and bucket
appear alongside the Broker origin in the run summary before the Environment
gate. The publisher checks the target binding and Broker origin after the gate,
and verifies signed releases against the retained
public keyring rather than deriving trust from the private key.
Before any R2 write, the protected job signs a disposable message and verifies
it with that retained public keyring. A wrong or unusable private key fails
without creating an immutable package object.

The `workflow-delivery-v3-r2-apt` Environment must restrict deployment to
`main` and require owner approval. Its `APT_AZURE_CLIENT_ID`,
`APT_AZURE_TENANT_ID`, `APT_AZURE_SUBSCRIPTION_ID` and
`APT_AZURE_KEY_VAULT` variables configure Azure OIDC. After approval and signing
preflight, the job requests an identity token for `urn:three:r2-oidc-broker`
and makes one exchange request at the retained HTTPS Broker origin. The
[Broker](../../../r2-oidc-broker/README.md) admits the protected publisher's
identity and uses its server-held R2 parent secret to
[sign an `apt-publish` child locally](../../../r2-oidc-broker/docs/adr/0002-local-apt-signing.md)
for the dedicated bucket. The child grants `GetObject` and `PutObject` for
direct S3 access. The workflow requests a 70-minute TTL at exchange, after
approval and setup. The token values remain in the protected publishing shell
and its child processes. A failed exchange stops publication. Provisioning must
verify the actual bucket and effective operation scope before activation. The Azure
identity needs secret-read access only for `apt-repository-signing-key` and
`apt-repository-signing-passphrase`; its federation must accept the protected
Environment subject and the Azure token-exchange audience. Provisioning and
verifying those settings are outside this source-only plan.

Store the exported OpenPGP secret key as a Key Vault secret using binary-file
base64 encoding, and the passphrase as a separate secret. The publisher job
requires a 32–128 character single-line passphrase using only letters, digits,
`_`, `-` and `=` so it can be safely masked in workflow output. The job
downloads the key only into a private temporary GnuPG home, imports it, and
removes that home on exit. It obtains the passphrase without placing it in a
workflow output or artifact. The verified public key and fingerprint must be
published independently for clients before the source is offered for use.
The protected job receives no product checkout and never runs the built product.

## Required verification

The [first-release operation and evidence protocol](r2-apt-first-release.md)
describes the bounded live checks and their evidence; it does not itself grant
permission to perform them.

- Exercise the public observer with signed fixture releases, absence,
  conflicting bytes, bad signatures and index digests, partial publication,
  and interrupted or ambiguous publisher outcomes. A mutable named index is
  not a substitute for the published By-Hash path.
- Build the qualified NativeAOT executable and all three DEBs independently
  from the same revision in distinct clean directories, compare hashes, and
  state the exact SDK, native compiler, operating system and other relevant
  build inputs. Packaging the same prebuilt executable twice does not establish
  whole-build reproducibility. An independent comparison provides evidence
  only for its tested revision, runner, toolchain and version; it does not
  establish equality with any previously published package.
- Before production acceptance, separately authorize and verify the real R2
  conditional writes and public cache behavior, including uncached release
  pointers and negative responses. Follow the client and systemd acceptance
  in [#2220](https://github.com/hcoona/three/issues/2220) for the new source.
- Update the product source, signing-key instructions and unattended-upgrades
  policy. The current publisher does not emit an `Origin` field, so the
  automatic-upgrade matching must use fields actually emitted by the new source.

The selected source revision, qualified originals, observation and native
outcomes remain associated with the request. Neither a local test nor a
passing workflow proves deployed R2 behavior or authorizes a release.
