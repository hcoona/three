# Bridge request models

[`BridgeContract.tla`](BridgeContract.tla) specifies the observable boundary of
one local request. The projection includes the authorized provider call,
interaction initiation, and the terminal caller result. A credential can be
delivered only for the selected binding, target, and operation and with an
admitted credential class. A terminal decision remains fixed.

The contract defines the set of bindings that match the target, account
selector, and operation. Exactly one match permits a provider call.
[`BridgeRequest.tla`](BridgeRequest.tla) uses that same rule and refines the
request with one additional variable for the pending provider candidate. The
provider may return material that fails validation. Cancellation can occur
between receipt and delivery. `Abstract` hides only the pending candidate, so
receipt stutters in the contract and the provider call, interaction, and
terminal result remain visible.

Use the [repository's locked TLC wrapper](../../../../../../docs/engineering/workspaces.md#tla).
From the repository root, with `name` naming one configuration, run the following.

```sh
model=src/private/app/dev-credential-bridge/docs/models
mise run tla:tlc -- -workers 1 -config "$model/$name.cfg" "$model/BridgeRequest.tla"
```

| Configuration                                                          | Required observation                                               |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------ |
| [`BridgeRequest`](BridgeRequest.cfg)                                   | Refines the abstract contract and releases pending material at end |
| [`AmbiguousBindingCounterexample`](AmbiguousBindingCounterexample.cfg) | Selecting one of several authorized bindings violates refinement   |
| [`InteractionCounterexample`](InteractionCounterexample.cfg)           | Starting interaction without permission violates refinement        |
| [`WrongTargetCounterexample`](WrongTargetCounterexample.cfg)           | Delivering material for another target violates refinement         |
| [`LateDeliveryCounterexample`](LateDeliveryCounterexample.cfg)         | Delivering after a cancelled request violates refinement           |

The finite model has four targets, two accounts, two providers, read and publish
operations, and three permission inputs. It includes two accounts authorized for
one repository and a separate unbound resource. Grant scopes, URI parsing, real
processes, npm environment inheritance, provider sign-in, and time passage are
left to concrete models or validation. It checks safety without a fairness
assumption. Acceptance of a real tool and provider combination requires evidence
at that boundary.

The refinement style follows Lamport's [Proving Safety Properties](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=39).
