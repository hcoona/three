# Owner Host Installation and Non-interactive Smoke Protocol

## Status and Subject

This protocol is non-executing until it and a Delivery Wave grant naming CI run
`47421499161` attempt `1` and archive SHA-256
`bb019673926089ced7e9149b9b8c73c2358427b0989b68de200fbf0505e9fa74` are accepted on
`main`. It covers one sequential campaign on the repository owner's current
Windows 11 x64 host and its existing signed-in Windows user session. WSL may orchestrate
Windows commands; Windows owns the process, broker, account state and installation.

The subject is `azureauth-unofficial-0.1.0-alpha.1001.ga9b3fcb3e3-win-x64.zip` from
GitHub Actions run `47421499161`, artifact `github-release-native-preparation-windows`
(`15889771250`), under `azureauth-release-native/`. Its preparation record identifies
commit `a9b3fcb3e3d5627de40fe70bcac8d6c00268aa95`, SDK `11.0.100`, and SHA-256
`bb019673926089ced7e9149b9b8c73c2358427b0989b68de200fbf0505e9fa74`. Verify the
downloaded bytes against that digest, the retained checksum and preparation record;
record the full commit, SDK, MSAL and Broker versions, OS build, package filename,
archive digest, and extracted file hashes before installation. The CI test
`NativeAzureAuthBuddyPreparationRetainsQualifiedOriginal` passed, but the overall CI
job and run failed in an unrelated ImageOcclusionEditor preparation test. This is an
owner-approved, unpublished development package, not a release or public-restore claim.

## Bounds and Preflight

The campaign permits one replacement sequence, including any rollback, and at most one
real authentication process start, including failed or interrupted starts. The startup
checks permit at most one each of installed `--version`, installed `--help`, and
installed malformed request. Each starts at most once and has a 30-second timeout; the
authentication call has a 130-second wall-clock timeout. Record each attempt as started
in a local sanitized ledger before invoking the process; if prior consumption or
termination is uncertain, stop rather than retry. No concurrent campaign is permitted.
No host experiment starts were consumed before this protocol's acceptance under that
grant.

Preflight reads the exact accepted grant and protocol revision, identifies the active
Windows session, and verifies the CI run, artifact, commit, preparation record, checksums
and archive. Stop if any identity, hash, package check or source verification fails. No
local build, private feed, package publication, installation or broker access occurs
during preflight.

## Replacement and Recovery

Verify the package checksum, archive contents and per-file hashes in a fresh temporary
staging directory. Record the old installation's relative file names and SHA-256 values
without reading account stores. Require the existing installation at
`%LOCALAPPDATA%\Programs\azureauth-unofficial` and a new absent, sibling backup path
with a unique campaign identifier. Reject reparse points and unexpected target paths.
Stop if any CLI process is using the installation. Rename the existing directory to the
backup, then rename the complete verified staging directory into the installation path
on the same volume. If the second rename fails, leave staging in place and restore the
backup directly. If a post-install hash comparison fails, move the new installation
aside before restoring the backup. Stop if recovery cannot be confirmed. Do not
modify PATH, registry, credentials, unrelated files, or the backup's contents. Retain
both the new installation and recoverable backup for the owner after the campaign.

## Local Checks and Authentication

Run `--version` and `--help` from the installed executable; require exit 0, the pinned
package version, and the unofficial product name. Run `authenticate --protocol 1`
without a profile or account: require a typed failure and exit 1, with no broker or
network access. Poll the CLI's owned process count at one-second intervals and stop on
an observed unexpected child, mismatch, timeout or prompt. Children that start and
exit between polls may not be observed.

For the sole real call, use the current Windows user's work-account UPN only if it is
available unambiguously from the Windows session; otherwise stop and obtain the owner's
selection privately. The UPN is not written to the ledger or public evidence. Use the
absolute Windows path to the installed `profiles\visual-studio-legacy-wam.json` as
`--profile`, public cloud, tenant `common`, and
Azure DevOps scope `499b84ac-1321-427f-aa17-267ca6975798/.default`. Invoke
`authenticate --protocol 1` with that profile, `--account-email`, `--scope`, and
`--interaction non-interactive-only` and `--telemetry off`. The existing work account and broker cache may be
read and receive ordinary session or cache updates. No account addition, sign-out,
consent change, cache clearing or downstream resource call is allowed. Stop immediately
on any unexpected interactive surface, timeout or unexpected state effect; terminate
and reap the process tree without launching a replacement. During the call, a Windows
launcher polls visible top-level windows belonging to the CLI process at one-second
intervals, without reading window text or interacting with controls. On a visible owned
window it terminates and reaps the CLI process tree and records only the fixed stop
category. Broker-owned windows in other processes may not be detected; absence of all
interactive UI remains unverified. Human interaction, if reported, also stops the call.

The Windows-native launcher concurrently drains stdout and stderr into separate buffers
of at most 64 KiB each. On overflow it kills and reaps the CLI process tree, discards
both buffers, and reports only `output_overflow`. On timeout it does the same and reports
only `timeout`. It parses JSON locally and prints or retains only the exit code,
the schema-enumerated `outcome` and booleans for expected fields. The
`interaction_required` result is an outcome, not a reason. Unrecognized outcomes become `unrecognized`; the raw
`reason` and all other values are never emitted. No raw
exception or process output is printed. The
launcher must first be exercised with synthetic success, overflow and timeout cases.
Before classifying an observation, validate the protocol result against the committed
result schema, require exit 0 for success and 1 for typed failure, and require
`interaction: silent` on success. Privately compare the returned account to the
selected UPN using the project's ordinal case-insensitive semantics, and require an
unexpired result, a nonzero tenant ID and the matching canonical Public Cloud authority.
Emit only the corresponding booleans. For the admitted `.default`
profile, scope-to-resource association follows the existing project validator and is
not independently proven by this call. An invalid result is recorded only as
`protocol_invalid`; never classify it as successful authentication.
Pass the locally resolved UPN in memory as the required CLI argument; it can be visible
to same-user process inspection during the call. Never print, persist, publicly disclose,
or place in shell history or logs the UPN, raw stdout/stderr, broker diagnostics, access
token, account identifiers, or credentials. Do not transmit those values except as
required by the authentication protocol. Treat successful silent acquisition and typed interaction-required as
observations with different outcomes; do not infer account or service support from either.
Do not decode a token or send it to a resource. Unknown broker and account state limits
interpretation.

The launcher and CLI both run as native Windows processes; WSL is only the control
shell and does not invoke the CLI directly. This campaign does not select or claim a
WSL caller or Linux broker path. Before execution, review the triggers in the accepted
`rechecks.yaml`, record their applicability, and complete any fired rechecks.

## Evidence and Completion

The ledger records the protocol revision, attempts and outcomes, elapsed times, source
and dependency versions, archive and installation hashes, replacement/backup disposition,
fixed error categories and stop conditions. It contains no private paths, account
identifiers, token data or raw output. Report only sanitized aggregate facts in the
project evidence record. Do not publish an archive or dispatch a release workflow.
Remove the Wave entry only after evidence and any deviation disposition are accepted;
retain the installed files and backup, and do not claim that local rollback reverses
broker or service state changes.
