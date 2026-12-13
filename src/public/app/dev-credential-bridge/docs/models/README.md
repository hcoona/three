# Bridge request models

[BridgeContract](BridgeContract.tla) describes what an operator can authorize
and what a local tool can receive. Static bindings assign a provider, account,
profile and set of operations to a target. A request can narrow the operator's
set by account and profile. A provider may be called only for exactly one
match. Its invocation carries the selected route and the effective caller
permission. Unknown and forbidden permission both yield a noninteractive
invocation. The result must contain usable material for the same provider,
profile, account, target and operation, or a failure with no credential.

[BridgeProvider](BridgeProvider.tla) adds one private variable for the material
awaiting validation. A provider can ask to interact, fail, or return material
with independent route fields and credential quality. Receipt leaves the
abstract state unchanged. Validation, failure and interruption release the
pending material. The public model records the delivered value at the
recipient. This does not grant the bridge reusable storage. A failed call ends
the request and cannot select another provider.

The singleton match is shared between the levels because the operator's binding
set has the same meaning at both boundaries. The invocation carries a concrete
route and permission, so a changed handoff is observable even when no prompt
or credential follows. A journey can instantiate the parameterized provider
specification with its own bindings and map a pending process reply to material.
The projection follows [Lamport, sections 8–10](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=38).

[BridgeRequest](BridgeRequest.tla) supplies a finite development and publishing
fixture. Two accounts share a repository and two profiles share one account on
a package feed. There is also an unbound target. The model has no dynamic rule
installation, bridge-owned credential cache or real sign-in. Targets stand for
normalized services, and quality stands for the tool's admitted credential
class. Individual adapters own parsing, host protocol and provider evidence.

## Checking the model

Run the [locked TLC wrapper](../../../../../../docs/engineering/workspaces.md#tla)
from the repository root. To run another row, replace `BridgeRequest.cfg` with
that configuration's name and the `.cfg` extension.

```sh
model=src/public/app/dev-credential-bridge/docs/models
mise run tla:tlc -- -workers 1 -config "$model/BridgeRequest.cfg" "$model/BridgeRequest.tla"
```

| Configuration                   | Expected observation                                                         |
| ------------------------------- | ---------------------------------------------------------------------------- |
| BridgeRequest                   | Public refinement and release of pending material hold.                      |
| AmbiguousBindingCounterexample  | Selecting from several matches violates the call contract.                   |
| PermissionHandoffCounterexample | Widening the invocation's permission violates refinement at launch.          |
| InteractionCounterexample       | Prompting without permission violates refinement at interaction.             |
| WrongTargetCounterexample       | Accepting material for another target violates refinement at delivery.       |
| LateDeliveryCounterexample      | Delivering after cancellation violates terminal stability.                   |
| CrossProfileRejectionWitness    | A usable response differing only in profile is rejected.                     |
| LocalPublishWitness             | A permitted explicit publisher profile delivers a credential for publishing. |
| InterruptAfterReceiptWitness    | Caller cancellation can discard material between receipt and delivery.       |

The witnesses intentionally negate reachable behaviors without changing the
provider. TLC explores safety without fairness. The finite fixture establishes
no provider integration or platform support claim.

The [Windows Git and Entra journey](../git-entra-windows.md#model-and-evidence)
maps Git's request, the child invocation, pending process response and Git
reply to this provider specification.

The [Windows NuGet journey](../nuget-entra-windows.md#checking-the-source-boundary)
maps the requested feed, the operator's account selection, downstream interaction
permission and the Basic credential response to the same provider and public contracts.
The feed's authority remains part of the source even when another host exposes the
same feed.
Restore and same-organization push use this source-authentication projection.
The target service separately authorizes the account's read or publish operation.
The [NuGet host session](NuGetHostSession.tla) follows issued credentials across
requests and checks which sets of active feeds can safely share a credential.

The [Windows Python journey](../python-entra-windows.md#model-and-evidence)
maps an exact index or upload endpoint, the local account selection, silent
acquisition and keyring replies to the Bridge contracts. A pipe is required
before provider launch. [The output mutation](PythonOutputCounterexample.cfg)
violates that launch invariant when the check is removed.

The [Windows npm and pnpm journey](../npm-entra-windows.md#model-and-evidence)
models a named binding and credential delivery via a registry-scoped process
environment. [The wrong-registry mutation](NpmWrongRegistryCounterexample.cfg)
violates refinement by installing the credential under the same feed's other
authority. [The alias witness](NpmAliasWitness.cfg) reaches a launch for that
authority with its own binding.

[WslInterop](WslInterop.tla) adds the shared Windows interop boundary to the
four existing adapter scenarios. It starts after binding selection. Available
interop permits one silent Windows call with the original profile. A valid
frame and a successful exit can arrive in either order. Both must precede
delivery. Failure or cancellation discards the frame and ends the request.
Use `WslInterop.cfg` with `WslInterop.tla`.
Substitute [WslEarlyDeliveryCounterexample.cfg](WslEarlyDeliveryCounterexample.cfg)
to see delivery before a successful exit violate `Confirmed`.
The model abstracts the executable mapping, pipe implementation, Windows
process cleanup and client-specific validation. Those need runtime checks.

[EntraAuthority](EntraAuthority.tla) checks the shared step after unique
binding selection. The Git and NuGet examples above retain their exact
tenant fixtures. The shared model varies the Profile policy, selector,
returned tenant and authority independently. Run [the configuration](EntraAuthority.cfg)
with `EntraAuthority.tla` to check `Bound` and `Confirmed`. The
[counterexample](EntraAuthorityCounterexample.cfg) admits a mismatched
authority for `common` and violates `Confirmed`. A trusted authority is
represented by its tenant. The model abstracts GUID parsing, account
matching, registration eligibility, MSAL transport and service permissions.
