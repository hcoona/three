# Giving bounded feedback

The old pre-write and commit hooks run too early. A plan against HEAD
after committing can even show no changed paths. A full CI job cannot
observe what the agent edits afterward. Following [ADR-0014](../02-architecture/adr/0014-engineering-authority.md),
APM delivers two [event bindings](../04-contracts/agent-feedback.md);
the matching CLI owns both the comparison and the advice. A new
deployment contract lets a workspace review it separately without
expanding the duties of the original-input guard.

[StopFeedback](../../specs/StopFeedback.tla) describes one session in
one worktree. The host supplies fresh, resumed and ordinary or continued
stop events. An immutable baseline captures a commit and a change
fingerprint, not an answer. Include the actual index, Git-visible dirty
paths, contents and owner execute bits, so a file already dirty on entry is
not mistaken for the starting edit. A missing or damaged anchor means
unknown, not the current HEAD. Use a private cache namespace keyed by
worktree, host and session. Never store event text or transcript paths.

On Stop, reject ineligible events before planning. An unchanged implicit
session needs no lookup. With new work but no handoff, a current job
is necessarily unobserved. For a supplied handoff use the
[status operation](../../../scopes/eng/docs/05-design/completion.md);
a matching decision and reference suppress another prompt, not manual
obligations. Compare both the work and handoff identity when bounding
repeated advice. An exclusive reservation precedes response publication.
On interruption a prompt may be lost; no attempt is replayed. A missing
reservation capability is not permission to send unbounded prompts.

File and tool operations stutter until capture or response. Assume stable
inputs, host session identity, eventual local I/O and accurate continuation
flags. On clients without a turn ID the host must mark resumed turns; no
exactly-once transport guarantee is made. The timeout bounds a single
host call, not a model's latency. The host may ignore output. See
[acceptance and the finite histories](../../verification/README.md#agent-completion).
