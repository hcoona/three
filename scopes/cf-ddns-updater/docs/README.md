# Cloudflare DDNS Updater

The [user guide](../README.md) and [APT instructions](07-operations/apt.md)
are for operators. This component owns the public `cf-ddns-updater`
command, not the release service or the host scheduler.

- app: [DDNS-001](06-acceptance/update.md#ddns-001) — [ReconcileBothOwners](../tests/Hcoona.CfDdnsUpdater.Tests/CycleTests.cs)
- app: [DDNS-002](06-acceptance/update.md#ddns-002) — [MainReportsMissingTokenFromDirectoryWithMalformedAppSettings](../tests/Hcoona.CfDdnsUpdater.Tests/ProgramBootstrapTests.cs)
- app: [DDNS-003](06-acceptance/update.md#ddns-003) — [test_linux_payload](../tests/test_cf_ddns_apt_packaging.py)
- app: [DDNS-004](06-acceptance/update.md#ddns-004) — manual: qualify native targets and operator lifecycle in authorized environments

Start from the [inherited obligations](03-requirements/update.md) and
[architecture](02-architecture/overview.md). The [contract](04-contracts/update.md)
maps one cycle to the [implementation design](05-design/update.md),
[model](../specs/Reconcile.tla) and [tests](../tests/README.md).
Use the [repository workflow](../../../repo/docs/01-governance/traceability.md#from-intent-to-acceptance)
and keep [delivery](06-acceptance/update.md#ddns-004) separate from a
passing development run.
