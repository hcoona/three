# Agent lifecycle feedback

[PLATFORM-011](../03-requirements/engineering-platform.md#platform-011)
adds a feedback opportunity at an ordinary turn end. The host may already
have shown a reply. A stop event is not proof that an agent claimed
completion. The hook does not parse conversation text, run the matrix
or direct an agent to exceed its authority.

## Preflight

In the trusted checkout, under the **same account, toolchain, cache
locations and environment as the host**, complete [local setup](../../../README.md#local-checks)
and run `mise run --quiet --raw eng -- --help` before enabling the
events. Check the actual exit and usage. This can evaluate and build
the locked CLI. NuGet may require HTTP metadata even when the package
store is populated. Make the configured sources or valid caches
available in that profile; do not disable restore checks. Recheck after
tool or environment changes. Preparation is not verification.

A cold restore can exceed the 30-second timeout on **each** invocation.
A client can then finish with no baseline or feedback despite a frozen
install. Check host activation and timeout logs. If unavailable, use
[manual status](../../../scopes/eng/docs/04-contracts/completion.md)
against the original base after resolving setup, or explicitly report
that missing observation. Never take silence for success or keep
retrying an unavailable tool.

## Trigger

Use the [frozen package](../../../scopes/agent-completion/docs/README.md)
only in a trusted Linux worktree. Its commands use the
[checkout launch task](bootstrap.md), which may execute build logic.
The host must supply a consistent session ID, working directory and
continuation indicator. A fresh session pins HEAD and observes existing
work. Resume and compaction must not reset this comparison. A subsequent
commit counts even with no dirty files.

By default, leave an unchanged starting state alone, even if it was
dirty. Set `ENG_AGENT_BASE` to the agreed **full commit ID** before
starting the host to include work already in progress. For a supervised
job, optionally select the [external handoff](../../../scopes/eng/docs/04-contracts/completion.md#optional-handoff)
with `ENG_AGENT_HANDOFF`. These are explicit opt-ins to inspecting the
existing range. Keep the session settings stable. Do not infer a base
from the report or select an attempt by arrival order.

Allow one corrective prompt for a distinct changed state with outstanding
work, or one for an uncertain comparison in a session. Suppress
continuations and repeated prompts, including repeated turn IDs when
available. Do not insist on another attempt. Report actual observations,
unavailable checks and manual work if the gap cannot be closed.
A changed state after a reminder may still need verification; the
[manual query](../../../scopes/eng/docs/04-contracts/completion.md) is
authoritative for the local observation, not a cached prompt.

## Event interface

Only `eng agent hook start` and `eng agent hook stop` use the native hook
wire format instead of the ordinary CLI result. The fixed commands read
one JSON event from stdin. Never use payload text as a command, path to
a transcript or instruction. On a handled event exit 0 with a JSON object;
use a nonempty fixed-form `reason` only for a corrective response.

| Deployed client | Event and input | Corrective decision |
| --- | --- | --- |
| [Copilot CLI](https://docs.github.com/en/copilot/reference/hooks-reference) | `sessionStart`, `agentStop`: `sessionId`, `cwd`; `stopReason=end_turn`, `stop_hook_active=false` | `block` |
| [Codex CLI](https://developers.openai.com/codex/hooks/) | `SessionStart`, `Stop`: `hook_event_name`, `session_id`, `cwd`; `turn_id`, `stop_hook_active=false` | `block` |
| [Antigravity CLI](https://antigravity.google/docs/hooks/) | `SessionStart`, `Stop`: `hookEventName`, `cwd`, top-level `conversationId=rootConversationId`; fully idle, `NO_TOOL_CALL`, `executionNum=0`, `continuationActive=false` | `continue` |

Do not continue an inactive, cancelled, subagent, repeated or ambiguous
event. Reject mixed lifecycle indicators before session access. In particular,
Antigravity starts do not carry the other clients' `source` field;
never treat a mixed resume as a fresh baseline.
Give failure and gap counts only for a matching observed decision. A neutral output, activation failure, unsupported host, timeout,
interruption, unreadable event or unavailable launcher supplies **no**
verification. The host controls actual invocation and delivery. Review
the [protocol and limits](../05-design/agent-feedback.md) and [client checks](../../verification/README.md#agent-completion).
