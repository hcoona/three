# Windows request lifetime models

[`EntraProcessContract.tla`](EntraProcessContract.tla) describes the observable
contract of one invocation. The model distinguishes the permission to start
interactive acquisition, commitment of the one terminal result, observation of
its complete write, and exit. The modeled exits `0`, `1`, and `2` designate a
successful result, a typed failure, and transport failure. The accepted
[process design](../../designs/windows-ado-authentication.md#result-diagnostics-and-compatibility)
and [result requirements](../../product/requirements/result-and-process-protocol.md)
own the protocol.

[`WindowsRequestLifetime.tla`](WindowsRequestLifetime.tla) refines the contract
with account discovery, silent and interactive acquisition, candidate
validation, cancellation or deadline latching, and owned UI cleanup. The
`Abstract` instance maps those internal states to the result boundary. A
started write commits its result. Observing completion sets the status to
preserve across later drain. A process may terminate with an unconfirmed
write and transport failure. A selected failure remains fixed. An abort chosen
before commitment prevents later success. When the deadline lands after
validation, the abstract event order admits both abort and delivery.

A provider interaction requirement during account discovery is terminal in
every mode. A requirement from silent acquisition can advance to the
interaction eligibility check. A validated interactive candidate waits for
owned UI closure before success can be committed. A cleanup failure converts
that candidate to `internal_failure` and preserves an earlier typed failure.
Stalled closure can lead the watchdog to exit with transport failure before
committing a result.

The broker window is a separate environment state. The app's exit releases
app-owned resources. WAM may keep an external window open after cancellation,
consistent with the existing
[Windows design limitation](../../designs/windows-ado-authentication.md#uml-ui-ownership-and-cancellation-sequence).

Use the [repository's locked TLC wrapper](../../../../../../../docs/engineering/workspaces.md#tla).
From the repository root, with `name` naming one configuration, run the following.

```sh
model=src/public/app/unofficial-microsoft-entra-authentication-cli/docs/architecture/models
mise run tla:tlc -- -workers 1 -config "$model/$name.cfg" "$model/WindowsRequestLifetime.tla"
```

| Configuration                                                            | Required observation                                                                     |
| ------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| [`WindowsRequestLifetime`](WindowsRequestLifetime.cfg)                   | Refines the process contract and satisfies the local safety invariants                   |
| [`SilentPromptCounterexample`](SilentPromptCounterexample.cfg)           | Starting interaction for a silent-only request violates refinement                       |
| [`ExitStatusCounterexample`](ExitStatusCounterexample.cfg)               | Replacing the status after observing result completion violates refinement               |
| [`LateCandidateCounterexample`](LateCandidateCounterexample.cfg)         | Accepting a candidate after an abort violates the abort invariant                        |
| [`SelectedFailureCounterexample`](SelectedFailureCounterexample.cfg)     | Replacing a selected failure violates the failure latch                                  |
| [`DiscoveryFallbackCounterexample`](DiscoveryFallbackCounterexample.cfg) | Starting interaction after discovery failure violates the UI restriction                 |
| [`UnclosedUiCounterexample`](UnclosedUiCounterexample.cfg)               | Committing interactive success with closure still pending violates the cleanup invariant |
| [`StalledCleanupWitness`](StalledCleanupWitness.cfg)                     | The watchdog can exit while closure is pending after candidate validation                |
| [`BrokerWindowWitness`](BrokerWindowWitness.cfg)                         | Cancellation and exit can leave an external WAM window open                              |

The check covers one invocation, three interaction modes, zero to two matching
accounts, and a few provider result classes. Candidate validation is an input
classification standing for identity, authority, scope, and request-binding
checks. Events abstract elapsed time, partial bytes, and dependencies. The
specification checks safety without scheduling fairness or a termination proof.
Platform behavior and correspondence with the implementation require evidence at
their respective boundaries.

The refinement style follows Lamport's [Proving Safety Properties](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=39).
