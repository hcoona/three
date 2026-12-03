# Cloudsmith APT release integration

The [APT caller](../../../../../../.github/workflows/workflow-delivery-v3-cloudsmith-apt-release.yml)
adopts the `cf-ddns-updater` APT build declared in its
[release unit](../../../../../public/app/cf-ddns-updater/workflow-delivery.release-unit.yml).
The [product guide](../../../../../public/app/cf-ddns-updater/docs/apt.md) owns
consumer installation and systemd lifecycle. [#1486](https://github.com/hcoona/three/issues/1486)
coordinates commissioning under the accepted
[Delivery Wave](../../../../../../docs/delivery-wave.md).

## Caller and destination

The destination is `cloudsmith-apt` in the Official channel. Live operation
requires an initial owner-authorized dispatch on `main` with a stable NBGV
version. The package set is `cf-ddns-updater` on `amd64`, component `main`,
one original for each of `debian/trixie`, `ubuntu/noble`, and `ubuntu/resolute`
in the public `hcoona/one` repository. The version is the upstream NBGV
version followed by `-1+<suite>`. A credential-free dry run can qualify a
prerelease with the first SemVer hyphen written as a Debian tilde.

Preparation uses the committed NativeAOT inputs and the same Linux x64 native
publish command as the portable GitHub Release. It verifies each Debian
package's metadata and extracted executable, then installs the actual original
on a clean container of its suite. It retains the request, qualification,
originals and digests for 45 days. The standard read/observe/describe and
publish/complete transfer boundaries apply. Public `Packages` metadata and
downloaded SHA-256 identity establish exact coordinates. Missing coordinates
allow a proposed write. Conflicting bytes, malformed indexes, and unverified
reads block it. The run summary presents the source revision, repository, suite,
file and SHA-256 for each proposed write before Environment review. The
publisher re-reads after the Environment gate, sends the
qualified originals with Cloudsmith's republishing flag disabled, and stops
after a failed or ambiguous package creation. A separate read-only job verifies
the complete set from the public CDN, including a bounded indexing wait when
Cloudsmith may have accepted a write.

The independent portable GitHub Release has its own dispatch and authorization.
To release the same product version through both destinations, select the same
reviewed source revision and check the retained preparation's revision and
upstream version for each request. APT uses the destination records and retained
evidence described above, and has no GitHub Release anchor under
[WD-RET-004](../requirements.md#retention-and-platform-state).
Repository release triage continues to use the portable GitHub Release baseline
for this unit. It does not assert APT publication.

## Security updates and release recovery

Runtime and dependency fixes require a new NativeAOT build. Review the
locked toolchain or dependency update, advance the product to a new upstream
version, and qualify all supported APT suites before seeking separate
Official release authority. Retain the last good packages and their version,
source revision and SHA-256 for recovery.

After a partial or ambiguous attempt, inspect the public APT observation and
the retained native outcomes. A fresh separately authorized request can
submit only missing coordinates while `main` still names the reviewed revision.
The caller re-observes that candidate and verifies the prepared originals.
Treat different bytes at the same version as a conflict. If `main` has advanced,
record the remaining coordinates and ask the owner to choose the recovery
disposition. To replace a defective release, qualify and publish a higher,
fixed version. An operator who needs to restore before the fix is published
can use `apt-cache policy cf-ddns-updater` to find the known-good version for
their suite and explicitly install that version with `apt-get install
--allow-downgrades cf-ddns-updater=<version>`.

## GitHub and Cloudsmith trust

The `workflow-delivery-v3-cloudsmith-apt` GitHub Environment requires the
repository owner to approve deployment and selects only the `main` branch.
Its `CLOUDSMITH_SERVICE_SLUG` variable names the dedicated Cloudsmith service
account with repository-level Write on `hcoona/one`. The Cloudsmith workspace
provider accepts GitHub's `https://token.actions.githubusercontent.com` issuer
and the following claims for that identity:

| Claim                 | Value                                                                                            |
| --------------------- | ------------------------------------------------------------------------------------------------ |
| `aud`                 | `cloudsmith`                                                                                     |
| `repository`          | `hcoona/three`                                                                                   |
| `repository_id`       | `1102295886`                                                                                     |
| `repository_owner_id` | `712433`                                                                                         |
| `ref`                 | `refs/heads/main`                                                                                |
| `workflow_ref`        | `hcoona/three/.github/workflows/workflow-delivery-v3-cloudsmith-apt-release.yml@refs/heads/main` |
| `environment`         | `workflow-delivery-v3-cloudsmith-apt`                                                            |
| `event_name`          | `workflow_dispatch`                                                                              |

Only the protected publisher and identity-check job receive `id-token: write`.
They run the retained control from the selected revision with no product
checkout or product execution, and exchange a GitHub token for a short-lived
Cloudsmith token. Ordinary dry runs, including pull request builds, build and
inspect packages without Cloudsmith credentials.

## Initial hosted identity verification

After this protocol and the workflow are accepted on `main`, record the
reviewed revision, Environment and Cloudsmith service slug in
[#1841](https://github.com/hcoona/three/issues/1841). Before each dispatch,
confirm and record the current Cloudsmith plan and trial state in the issue.
The result applies to that observed state. Post-trial OIDC access is a
planning assumption. Confirm the provider and repository-scoped Write
before asking the owner for an explicit `identity-check` dispatch. Check the issue and
workflow history for all earlier identity-check starts, including cancelled
runs, and record the available attempt count. Confirm that the dispatch
selected the reviewed `main` revision and wait for the owner to approve the
protected job.

The `identity-check` mode builds only the control, exchanges a GitHub OIDC
token, and verifies the expected service slug with Cloudsmith's
authenticated `GET /v1/user/self/`. It exercises zero package uploads or
package mutations. Record the GitHub run ID, run attempt, selected revision,
Environment approval and the identity check result in #1841. The issue
retains the sanitized result and links to the approval and workflow run. The
job retains its ordinary control artifact for 45 days and uses short-lived
tokens in memory. Outputs and records contain no tokens or raw response
bodies. This verifies the hosted trust exchange and account identity, with
permission scope verified in provider configuration.

The commissioning Wave authorizes at most two hosted identity-check starts,
including failed and aborted attempts. Stop on an unexpected plan, trust, or
permission state and record the outcome. A second attempt requires a separate
explicit dispatch instruction and a new Environment approval. Use a fresh
dispatch for that attempt. The owner reviews the resulting evidence before
the Wave can be retired. An Official publish dispatch needs separate authority.
