# Notification interfaces

These are the boundaries of the [functional specification](../03-requirements/notifier.md).
See the [models](../../verification/README.md) for checked bounds, not a
claim that a host supplies all the assumed observations.

## Installation

With a known install root, Copilot home and complete list of settings
targets, `user install` configures the worker and shared extension.
A dedicated legacy Local file needs both desktop and Server references
removed before deletion. A mixed file must keep its other commands and
registration. Identity matters: a worker that no longer implements
`hook` cannot stand in for the old one. Keep user choices, stored values
unless explicitly replaced and pending events. A refused write returns
failure, not a successful rollback. Allow service interruption and retry
from the remaining files. Full uninstall removes managed payloads and
queue, not unrelated files. Secret deletion needs an explicit request.
Health reports local state, not editor admission.

## Event source

For a root chat with an admitted extension, identify a completion by
conversation and turn, not by the callback channel. Queue and autopilot
progress and unresolved requests gate eligibility. Identified child
activity cannot open a root turn or supply a root response. A root
non-aborted idle can publish one completion for current work. A subsequent
root turn is another opportunity. A current summary is preferable;
absence is not a reason to wait for a new model call.

For outstanding questions a usable identity is the session, request kind
and request ID. Equal text does not merge requests. Repeating an outstanding
request may retry its existing ready file, not publish a new one after
consumption. A matching answer before dispatch cancels only that request;
abort cancels all pending ones. The [host comparison](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/harness-observations.md#event-sources-and-their-limits)
explains the weaker case: an absent ID falls back to the event on creation,
but a resolution without an ID can clear the entire kind. The multi-request
check assumes usable IDs, not a guarantee that real clients emit overlaps.

## Queue and delivery

The [event format](../../src/Models/AppModels.cs) carries session, event,
kind, timestamp and workspace, with optional summary, source, message and
delivery time. The extension publishes a complete ready file and requests
`copilot-cli session-event --event-file PATH`. Ready and working paths
describe the same event. Only the exclusive owner may settle it. The
final cancellation check precedes dispatch; a later marker cannot retract
a send. A fresh session can retry ready or abandoned work. Recovery
assumes a common path, worker protocol and OS object namespace.

A worker reads each explicit runtime destination field before falling back
to its stored counterpart. A queued event does not pin credentials. Keep
the destination stable while draining the queue. A usable concise summary
can span several HTML messages. Keep identifying context on each.
Confirmed delivery consumes the event. A rejected send with no confirmed
part restores uncancelled work. After a confirmed prefix, discard the
event on failure to avoid replaying that prefix; the tail may be lost.
Both failures return 1. Invalid data is discarded, not retried.
Acknowledgement loss or a crash can still duplicate a remote effect.
No ordering across detached deliveries, eventual service availability or
exactly-once delivery is assumed.

Use the [upgrade, recovery and destination procedures](../../README.md#migrating-from-local)
and the [verification boundary](../06-acceptance/distribution.md).
