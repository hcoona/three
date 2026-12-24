# From review to receipt

[Admission](../../specs/DeploymentAdmission.tla) compares authenticated
claim classes and the reviewed tuple against [Permitted](../../specs/UpdateValues.tla).
[BrokerUpdate](../../specs/BrokerUpdate.tla) starts with no live version,
designation, activation or report. An optional administrative bootstrap
supplies a baseline. [UpdateProtocol](../../specs/UpdateProtocol.tla)
joins the Deployer's allowed calls, commands and reports to the
Broker's available, live and good releases, activation history and upload
replies. Hide uploads and commands to recover the public update.

[WorkerUpdateComposition](../../specs/WorkerUpdateComposition.tla)
projects [client state](../../specs/DeployerSteps.tla) and the
[version table](../../../r2-oidc-broker/specs/BrokerVersions.tla) through
their two views. It checks both interfaces, the protocol and the public
contract. The server has no shared mutable current-job slot.

For an administrator's bootstrap or restore, project the actual allocation
to the platform's single `selected` field only **after** the
[entry-list check](../06-acceptance/update.md#dep-006). The model can check
eligibility and exact selection but cannot distinguish an extra 0% entry.

| Concrete boundary | Step and observation |
| --- | --- |
| `verifyGithubToken`, `admittedIdentity` | Authenticate the dedicated main dispatch and retain its run and signed SHA. Local verification stutters for the external observer. |
| `parseBundle`, `approvedArtifact` | Authorize the reviewed revision, bytes and fixed settings. Eligibility alone cannot publish a version. |
| `deploy` | Store a version with `deploy=false`, bind the returned ID to this invocation, then send exactly that ID. Transport associates a reply with its own request. |
| Provider applies the command | Activation changes the selected release and ledger. The ledger is a model observation, not a required Worker database. |
| `deploymentMatches`, client `deploy` | Confirm only the exact single allocation at 100%. Confirmation may follow a later activation. Preserve escaped IDs in stdout even on summary failure. |
| Uncertain reply | `LoseReply` forbids later success for this caller. A transport loss before sending may instead stutter. Neither case justifies an inferred rollback. |

The original deployment fixtures use at most two allocated versions and
deployment IDs plus an optional baseline. Loss-free progress assumes weak
fairness per job and sufficient IDs. Arbitrarily lost replies do not
satisfy that assumption. Keep [all inherited cases](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/models/README.md),
including mixed identities, repeated revisions, exact restore and a pending
command applying after restore. The Broker port's standalone case now
[lives with its owner](../../../r2-oidc-broker/tests/test_worker_exchange.py).
The one-call `ForwardOnly` fixture has 46 distinct states
([stale count](https://github.com/hcoona/three/issues/2652)).

## Separate local helpers

[MutationGuard](../../specs/MutationGuard.tla) starts with both counters
zero. One submitted write may produce several physical starts. Guarded
dispatch and start callbacks consume different budgets. The eight
[oracle histories](../../verification/GuardOracle.tla) compare each
decision, including reads after stop. Two plans start A and dispatch B.
A's error or redirect stops the guard. B's late start must abort without
forwarding; both counters stay at two dispatches and one accepted start.
Handler identity is concrete; the model sees only the event order. Native
cases also exercise wrong origins, targets, methods and request limits.

In [the isolated rehearsal](../06-acceptance/update.md#dep-010), count
the dispatch when it reaches the transport, and the start when allowed
through the guarded handler. A refused stream can cause another start
without another dispatch. In this control only, a synthetic dispatcher
re-enables HTTP/2 to induce that replay. The thirteenth callback stops
without sending stream thirteen. These finite observations neither prove
a bound for another client nor establish hosted progress.

[OperatorHandoff](../../specs/OperatorHandoff.tla) tracks a single attempt.
Verification precedes the one handoff via stdin. Metadata preparation and
pipe creation do not confirm execution. Timeout or interruption latches
stop; even a late zero exit cannot confirm. An unsuccessful group signal
can leave the caller uncertain about the child. No liveness, host routing
or actual deployment is inferred from this model.
