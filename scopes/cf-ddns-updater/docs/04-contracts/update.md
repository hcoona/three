# Observing a single invocation

The [configuration and DNS requirements](../03-requirements/update.md)
govern both address families. The [runner](../../src/ReconciliationApp.cs)
owns target isolation and the summary. Trace owns the family-specific
observation, the zone resolver the most specific match, the API client
the complete pages and the record client the mutation body. A failed
page is not evidence that the rest of a zone is empty. A denied write
is still an attempted write. No rollback of another domain is implied.

## Finite comparison for DDNS-001

[Reconcile](../../specs/Reconcile.tla) starts after a single successful
IPv4 lookup with IPv6 disabled and two distinct canonical names. The
state is a pair of target phases and records seen plus an exit slot.
Each target advances independently. A zone failure ends only that target.
Otherwise one item arrives on each of two pages. A failed second read
blocks the target, even when the first record looked safe to update.

| Profile | Page one, page two or failure | Required effect |
| --- | --- | --- |
| missing | TXT, TXT | One DNS-only POST with automatic TTL |
| stale | Old A, TXT | One PUT for the A ID with new content and original metadata |
| current | Current A, TXT | No write |
| duplicate | Old A, current A | Reject without writing |
| alias | TXT, CNAME | Reject without writing |
| proxy | Proxied current A, TXT | Reject even though content matches |
| pageError | Old A, failed reply | Reject without writing |
| writeError | TXT, TXT; creation denied | POST attempted, count a failure |
| zoneError | Zone lookup rejected | Do not read or write records |

The model groups unrelated records; the only two matching A records
in this domain are distinct. This abstraction would not suffice for
arbitrary multiplicities. `Advance` observes the zone reply, each page,
the decision to send and the eventual acknowledgement or rejection.
Internal parsing and logging stutter. Check outgoing requests even
on failure. `Report` closes the summary only after both targets, with
zero iff neither failed. Assume stable snapshots, well-formed pages
and terminating operations, not cancellation or partial network effects.
Weak fairness of `Next` gives finite progress. The model permits either
target order; it does not predict arbitrary service behavior.

## Consumer boundary

A missing token is checked through the application process, not by
testing a parser in isolation. [Linux development checks](../../tests/README.md)
use the SDK's NativeAOT publish tree, excluding separate debug symbols,
as the candidate portable payload. They compare clean extraction with
the required files and the actual executable. The [Debian builder](../../packaging/deb/build.py)
is an importable product module. Its three control files are package
inputs copied into `DEBIAN` under their native names, not repository
launchers. The [original release declaration](https://github.com/hcoona/three/blob/79814d72d4830154e94835ad913421d30ee0c3ca/src/public/app/cf-ddns-updater/workflow-delivery.release-unit.yml)
remains the reference for the independently operated upstream release;
it is not an active registration in this checkout.
