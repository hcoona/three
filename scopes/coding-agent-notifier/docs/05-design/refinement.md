# From callbacks and files to observations

The [contract](../04-contracts/notifications.md) distinguishes a decision
from publication, a send attempt and its receipt.

## Installation cuts

The [installation model](../../specs/Installation.tla) starts with a fresh
root or a known old executable, dedicated hook and subset of settings
references. `InstallAsync` and `UninstallAsync` in the [user commands](../../src/Commands/UserCommandService.cs)
validate paths first. Discovery and planning do not mutate user state.
`RemoveLocalRegistrationsAsync` plans changes, then the [settings writer](../../src/VsCodeSettingsManager.cs)
compares the snapshot before each replacement (`Write`). An intervening
change can refuse a write and leave a timestamped review candidate.
That comparison and replacement are not one atomic filesystem operation:
a writer between them is outside the model. Check legacy command ownership
with the [hook manager](../../src/UserHookConfigurationManager.cs).

Successful registration removal is visible even if the next write fails.
`RemoveHook` precedes `UpdateBinary`; extension installation is a further
commit, not part of a single atomic install. Uninstall may remove the
extension first. `Retry` reads current files rather than replaying old
writes. [InstallationReplay](../../specs/InstallationReplay.tla) fixes
the desktop edit and failed Server write, retry and uninstall. Repeating
the successful install stutters at the four sampled cuts; xUnit checks
its unchanged snapshot separately. Only the scheduled replay assumes
weak fairness of the next step. General cleanup need not succeed.

## Admission and summary

[NotificationIntent](../../specs/NotificationIntent.tla) starts with empty
history. A decision appends an observation and an eligibility result;
the successful-path duplicate comparison assumes prior deliveries were
acknowledged and remembered. [HarnessEvidence](../../specs/HarnessEvidence.tla)
hides one distinction at a time. Its scope denotes an independent
conversation. The [extension](../../src/CopilotCliExtensionManager.cs)
assumes distinct session IDs for independent conversations sharing the
spool. A changed working directory updates context; it is not a new
session or a new deduplication namespace.

[SessionLifecycle](../../specs/SessionLifecycle.tla) keeps root activity,
queued work, the autopilot task gate and one question per turn. Queue
refresh, summary selection and answering stutter at the intent boundary.
Treat a trusted queue snapshot as current. An idle held while a refresh
is pending can be reconsidered when the queue clears. The model does
not resolve late or stale host observations. `startRootActivity` resets
the generation, `chooseSummary` compares the current task and main
message timestamps, and `handleSessionIdle` tests the gates. An admitted
candidate can still be cancelled. Activity generation plays the role of
the assignment in [SummaryHandoff](../../specs/SummaryHandoff.tla);
the Local nonce and pending handoff branch is historical. No current
dependency on Local files is implied.

For the active nonblocking case, [FallbackReplay](../../specs/FallbackReplay.tla)
drives two eligible interactive stops through that same lifecycle. The
first has a current summary. The second has none: the child response
is invisible at this boundary. The driver supplies both idles; weak
fairness excludes indefinitely delaying an enabled step. Require two
positive decisions and fallback on the second. Waiting for content that
never arrives violates progress even though it cannot violate the old
pending-handoff invariant. This guarantees neither host callbacks nor
HTTP delivery.

## Independent questions

[RequestWindow](../../specs/RequestWindow.tla) starts with three root
requests in an interactive chat: elicitation/r1, elicitation/r2 and
user_input/r1, in that order. All ask the same question. Child answers
stutter. Each digit in the observation names an answered request by
position; zero means none. A final idle or abort ends the window.
Repeated idle stutters. Compare all ordered prefixes before any worker
dispatch. `removePendingRequest` maps one answer to one identity.
For a normal idle only the remaining requests may send, or, if none,
one root completion. On abort no send is allowed.

The [Node peer](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs)
records launches while the extension writes real files. The
[worker tests](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
then consume each file. Compare event ID, type, workspace and cancellation
at the cut, the actual HTTP effect through an in-memory transport,
and an empty final spool. Exit 0 alone cannot distinguish a suppressed
request from a sent one. `Settles` assumes weak fairness of the bounded
driver, not that a user answers.

## Claim and recovery

In [SpoolDelivery](../../specs/SpoolDelivery.tla) a file is already ready.
The [worker](../../src/Commands/CopilotCliNotificationService.cs) creates
a named per-user mutex for the normalized ready path. Creation, not a
thread-affine lock, grants ownership through settlement. Losing a claim
stutters without touching the marker. Rename maps to `Claim`; an orphan
takeover processes the working file in place, collapsing `Recover` and
a new claim. Age schedules an attempt but does not grant ownership.
The cancellation check commits to `Dispatch`. Remote acceptance maps to
`Accept`; deletion or restoration maps to `Settle`. `Crash` allows an
unknown outcome. [SpoolReplay](../../specs/SpoolReplay.tla) fills in the
unobserved steps of a paused HTTP schedule, not an arbitrary execution.

## Two-part settlement

[PartDelivery](../../specs/PartDelivery.tla) isolates the successful-IO,
no-crash case for an uncancelled two-part notification. Code 2 denotes
no return yet. A `Send` ends with one response after any internal retry;
only a positive response advances the confirmed prefix. Weak fairness
means the fixture keeps granting the next step. It does not guarantee
transport progress in production.

The worker limits the completion preview to 1,600 UTF-16 code units
before an ellipsis; this is not a promise to forward an entire transcript.
The [composer](../../src/Notifications/NotificationComposer.cs) budgets
encoded text and repeats the identifying header. The two-turn fixture
uses 1,000 ampersands plus `End`, within the preview limit but requiring
two parts after escaping. Deliver a later turn with no summary first.
Distinguish both event times from the fixed worker clock on each part.
For the earlier result compare headers and reassembled summary, submitted
part count, exit, remaining files and byte-exact recovery after first-part
rejection. [TelegramBotClient](../../src/Notifications/TelegramBotClient.cs)
reports prior success on a later failure. The worker must not requeue
that prefix. Neither the model nor the controlled transport proves a
remote receipt or recovery after power loss.
