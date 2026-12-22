# Acceptance for one update and its consumers

## DDNS-001

Refines [DDNS-001](../03-requirements/update.md#ddns-001) via [RunAsync](../../src/ReconciliationApp.cs): the [page reader](../../src/CloudflareApiClient.cs) must finish before the [record client](../../src/CloudflareDnsRecordClient.cs) sends a mutation. The two final phases give the independent outcomes and combined exit.
TLA+: [Advance](../../specs/Reconcile.tla) → [Conservative](../../verification/CycleOracle.cfg)

Use the [two-owner contract](../04-contracts/update.md#finite-comparison-for-ddns-001).
Check all 81 ordered pairs against the instrumented HTTP boundary
of the production services in [CycleTests](../../tests/Hcoona.CfDdnsUpdater.Tests/CycleTests.cs).
Require exact request methods, paths and JSON, including TTL, tags,
comment and settings. Reject extra calls. Match the outcome span for
each owner (zone failure or reconciliation), the summary counts and
exit, and allow either owner to go first. An exception in the handler
alone cannot establish a rejection: the caller may catch it.

The [oracle check](../../tests/test_cycles.py) must also establish
`Complete`, `ExactExit`, `Finishes` and exact agreement with the
[native input table](../../verification/cycles.json). Reading an old A
record and treating a failed last page as empty must violate
`Conservative`. Stopping on a failure must violate `Complete`;
using only owner two's outcome must violate `ExactExit`, regardless of
the order of completion. For a concrete
control, return just the preceding records from the API client on
a failed second page: [every pair containing pageError](https://github.com/hcoona/three/issues/2602)
must now fail the comparison. This is not a claim about live writes.

Keep the [original orchestration scenarios](../../tests/Hcoona.CfDdnsUpdater.Tests/ReconciliationAppTests.cs),
including IPv6 equivalence, partial discovery failure, CNAMEs, duplicate
records, timeouts and logging. Run all native cases, not only the model rows.

## DDNS-002

Refines [DDNS-002](../03-requirements/update.md#ddns-002) via [Main](../../src/Program.cs): the [environment validator](../../src/CloudflareConfigurationValidator.cs) supplies the failure seen at the command boundary.
Predicate: with no token, even next to malformed appsettings.json, require exit 1 and the missing-token configuration diagnostic. These fixed process inputs and outputs suffice for this startup check, not the network protocol.

Use the [bootstrap suite](../../tests/Hcoona.CfDdnsUpdater.Tests/ProgramBootstrapTests.cs)
and repeat in the [extracted payload](../../tests/test_cf_ddns_apt_packaging.py).
The native suite checks that invalid options do not reach target work.

## DDNS-003

Refines [DDNS-003](../03-requirements/update.md#ddns-003) via [build](../../packaging/deb/build.py): the [publish inputs](../../src/CfDdnsUpdater.csproj), executable and [service](../07-operations/systemd/cf-ddns-updater.service.example) determine the portable and Debian trees.
Predicate: compare exact archived paths, modes, required dependencies, links and file bytes to the Linux payload and suite contract. A fixed executable, version, suite and epoch must reproduce the same Debian bytes; no service lifecycle is inferred.

Run the [Linux tests](../../tests/test_cf_ddns_apt_packaging.py).
A link into an unshipped checkout, a changed executable, a dropped legal
notice or a service pointing at the manual install must fail. Check the
three suite-specific ICU dependencies, control scripts and empty
configuration directory without executing a maintainer script. Inspect
the stored members before extraction: require `0755` for the updater,
maintainer programs and Debian directories, and `0644` for other files.
An executable README or a service with mode `0600` must fail even if
every byte is correct.

## DDNS-004

Refines [DDNS-004](../03-requirements/update.md#ddns-004) via [RunAsync](../../src/ReconciliationApp.cs): the host schedules the installed one-shot program; the [timer](../07-operations/systemd/cf-ddns-updater.timer.example) is a separate artifact.
Predicate: for each named distribution compare the observed archive, supported platform, version, package state and operator configuration before and after each specified operation. This manual release checklist does not model arbitrary host transitions.

Do not release or upgrade an installation from this independent history.
Before delivery, resolve version height continuity and qualify the
[upstream native matrix](https://github.com/hcoona/three/blob/79814d72d4830154e94835ad913421d30ee0c3ca/src/private/app/workflow-delivery/docs/integration/github-release.md#portable-nativeaot-preparation)
on the authorized revision. Check version, commit, complete original
payloads and clean extraction. Linux x64 and Windows x64 have runtime
support; Linux ARM64 and both macOS archives are build only.

Use the [original isolated consumer](https://github.com/hcoona/three/blob/79814d72d4830154e94835ad913421d30ee0c3ca/src/public/app/cf-ddns-updater/packaging/deb/consume.sh)
as the installation checklist for each named suite, not a development
launcher. With separate authorization verify package identity, dedicated
account, units, missing-token exit and initially disabled timer. Check
[manual migration, upgrades and removal](../07-operations/apt.md):
preserve local overrides, enablement and configuration on upgrade;
retain configuration on removal, clear the packaged configuration on
purge. No DNS cleanup. The registered upstream release service owns the
[separate packaging and clean installation gates](https://github.com/hcoona/three/blob/79814d72d4830154e94835ad913421d30ee0c3ca/src/private/app/workflow-delivery/Release/R2AptPreparation.cs).
Local extraction, including a green smoke run, cannot close these gates.
