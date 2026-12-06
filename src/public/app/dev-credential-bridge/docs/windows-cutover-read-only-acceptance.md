# Windows cutover read-only acceptance

This protocol exercises the portable Windows x64 Bridge against the repository
and private package sources designated by the owner. Execute it
under the matching [Delivery Wave grant](../../../../../docs/delivery-wave.md)
accepted on main. The subject is a credential-free built Bridge archive from
main with session configuration support and a separately built Unofficial Entra
CLI with the confirmed Windows result-delivery behavior. Record the source
commits, archive or executable SHA-256 values, Windows build and the versions
of Git, the SDK or the package clients used in that run before starting.

## Preflight

Use the existing Windows 11 x64 work session and the work account selected by
the owner. Resolve the account and resource tenant using the session and the
owner's local configuration. Use the explicit Windows Client Profile selected
for that identity. Resolve the repository and checkout path before cloning.
Select the feed and package before restoring. An ambiguous input stops the
affected preflight. Keep the private paths, account identifiers, URLs and
package coordinates in the workstation-local setup.

Build or obtain the reviewed artifacts without private feeds. Use a new
owner-local temporary directory for the archives, Bridge configuration, test
project and NuGet caches. Keep the selected Entra CLI separate from the Bridge
bundle and use its absolute path in the session configuration. Use normal WAM
session reuse with silent-only acquisition. The approved effects include ordinary
broker-managed reuse or renewal, a repository clone and a package read. Retain
the checkout at the location designated by the owner. The harness creates and
removes its own temporary validation directory.

## Runs

The Git allocation covers the original clone and its approved diagnostic
follow-up, including failed or interrupted starts. Before each Git or NuGet
start, commit its action and start state to its own local ledger. An occupied
or uncertain ledger prevents reuse of that invocation. Use process-scoped
configuration for each command and the reviewed binding for the selected
account and Client Profile.

- Run Git for Windows with the extracted helper as its sole helper and with
  prompting disabled. Clone the designated Azure Repos HTTPS repository to the
  owner's vacant checkout path with depth one, a single branch and no tags.
  Disable recursive submodule fetch and Git LFS materialization. Require exit
  zero and a checkout with the expected origin and a HEAD within 240 seconds.
- Run the Windows SDK's `dotnet restore` for a minimal temporary project that
  references an existing package at the expected version. Use the designated
  private v3 source from the checkout in an explicit NuGet config and a fresh
  package directory.
  Add nuget.org only for public dependencies if the project requires it. Use
  only the extracted Bridge plugin. Keep certificate generation disabled at
  SDK startup. Use noninteractive restore and require exit zero and the expected
  package and version in the fresh directory within 240 seconds.

Keep stdout and stderr in bounded local capture. Limit each result receipt to
the result category, known process exit codes and boolean observations about
the run and cleanup. The diagnostic follow-up also permits the bounded trace
fields defined below.
A timeout, unexpected prompt or host effect ends the affected process and the
remaining campaign. Reap owned processes and remove the temporary configuration
and package data. Keep the sanitized ledger and source identity record. Use
existing Entra error categories or client error codes for diagnosis without
recording credential material or private target details.

## Git diagnostic follow-up

Preserve the original start ledger and receipt. Proceed only after a recorded
failure with process and configuration cleanup confirmed and the designated
checkout still vacant. Use the same owner-confirmed remote, checkout, work
account, tenant and Client Profile, with a separate vacant follow-up ledger.
Keep the original clone arguments, prompting prohibition and deadline.

Enable `GIT_TRACE`, `GIT_TRACE_CURL`, `GIT_TRACE_CURL_NO_DATA` and
`GIT_TRACE_REDACT` for the follow-up process, each with value `1`. Keep both
output streams in bounded memory. With a complete capture, add fixed Git and
Bridge outcome categories, at most eight distinct HTTP status codes, and
booleans for an outgoing authorization header and a redirect. A capture limit,
read failure, timeout or unexpected prompt leaves the trace fields unknown.
Retain the stop reason and any known process exit code. Discard the captured
output. Treat a repository-unavailable response as ambiguous between path and
permissions.
Exclude all header values, URLs, raw logs and credential material from the
receipt. [Git trace settings](https://git-scm.com/docs/git#_environment_variables)

## NuGet restore diagnostics

Preserve earlier start ledgers and receipts. Before a diagnostic restore
following a recorded failure, confirm process and temporary directory cleanup.
Use the same host, work session, account, tenant, Client Profile, feed, package
and version. Verify the checkout's NuGet source configuration against the
original selection.
Resolve the Windows SDK pinned by the checkout and use the target framework
under which the package was locked. Confirm the SDK before the restore start.

Use that SDK for an isolated noninteractive restore within 240 seconds. Use
the extracted Bridge as the only credential provider. Use the designated feed
as the sole source and map only the selected package to it.
Use a minimal project, fresh caches, and suppress audit requests, build-server
reuse and SDK certificate generation. Require exit zero, the expected package
and version in the assets and fresh cache, cache metadata identifying the
designated source, and a NuGet SHA-512 content hash matching the checkout
lockfile. Compute the content hash from the restored archive with the selected
SDK's NuGet package reader.

Capture stdout and stderr in bounded memory. The receipt may retain a fixed
result category, the process exit code, known NuGet or SDK diagnostic codes,
observed HTTP refusal statuses 401, 403 or 407, and boolean observations about
package, source, digest and cleanup checks. Missing or truncated diagnostics
leave the affected observations unknown. Discard the captured output. Retain
only sanitized receipts and workstation-local input identities. Treat any
HTTP status as an observation of this run. A passing result establishes restore
acceptance for the observed host, SDK, identity and feed.

When investigating lock-screen behavior, record whether the Windows session
is locked, unlocked or unknown immediately before and after the restore. An
unlocked-session diagnostic requires a known unlocked observation before
the start. The two observations describe the sampled states.

To observe credential requests, a local observer may run the exact extracted
Bridge plugin and forward the NuGet protocol streams unchanged. Keep a
bounded receipt of request and retry counts, response categories, and whether
the observation completed. Use fixed categories for recognized Bridge outcomes.
Keep the credential payloads, source URIs, requests and responses out of
retained output. An incomplete observation leaves the missing events unknown.

## Python and npm downloads

Use the same checkout, Windows work account, tenant and Client Profile.
Select one package and exact version per invocation from the checkout's
lockfiles. Bind the exact private index or registry recorded in the checkout's
configuration or lockfile for that package. Use fresh temporary directories
for configuration, downloads and client caches. Keep the source and package
coordinates in the workstation-local setup.

Count up to 1,000 combined Python and npm download starts, including failed
or interrupted starts. Before each invocation commit its start under a unique
slot in one local campaign ledger shared by both clients. An uncertain
count or occupied slot prevents reuse. Begin with one package per ecosystem.
Use silent-only acquisition, 240 seconds per invocation, and the capture,
stop, cleanup and receipt rules above.

- Run the Windows Python client with the extracted Bridge keyring helper and
  the selected private index as its only source. Use `pip download` with
  subprocess keyring, wheels only, dependency resolution disabled and prompts
  disabled. Require the selected wheel in the temporary download directory.
- Run the Windows npm client through the extracted Bridge script wrapper with
  the exact registry binding. Use `npm pack` for the locked package and version,
  with the selected registry, lifecycle scripts disabled and an isolated
  output directory. Require the selected tarball there.

Require exit zero and verify the artifact digest against the lockfile when
available. Retain sanitized outcomes and clean up download and cache data.
Successful runs apply to the observed client, host, account and selected
targets. Publication, installation, account and registration changes require
their own evidence and applicable authorization.
