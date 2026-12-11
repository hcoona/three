# Checking the Broker exchange and its deployment

The [refinement tree](../../README.md#refinement-tree) links the two Worker
projects. All exchange and federation configurations live beside this guide. The
[TLA+ source directory][models] holds one copy of each module for SANY and
TLC. The [record bindings][bindings] assign the exchange specifications,
BrokerInterface and BrokerVersions to the Broker. The Deployer owns the
external update contract in BrokerUpdate, including job confirmation, its
update protocol, and the joint federation and routing models.
The [update suite][update] also checks concurrent deployments, reply
correlation and operator recovery independently of credential exchange.

## What the checks establish

| Concrete behavior                              | Abstract observation or obligation                                                                                                                                                                                                                 |
| ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `BrokerExchangeProtocol` to `ExchangeContract` | Project each concrete lane into its call's public record. Receiving, verifying and preparing can all appear as pending. Project the exact provider order at submission, the actual child at mint and the publisher response at delivery.           |
| `ExchangePolicy`                               | Compare each identity decision to the public predicate. For each permission decision, compare the returned preset with the requested operations, allowed policy and parent rights.                                                                 |
| `FederationProtocol` to `FederationContract`   | Hide protocol-local upload, command and pending route state. Retain the update result, selected and serving releases, each pinned request and all observable exchange transitions.                                                                 |
| `WorkerFederation` to `FederationProtocol`     | Project both concrete update components through their existing views and each exchange lane through its public view. At dispatch, the only policy input comes from the serving edge. Each independent branch may stutter while the other advances. |

The joint contract derives eligible edge releases from recorded activations
and the administrator's actual bootstrap, if any. The first-deployment witness
also reaches a modeled exchange without a bootstrap version. It does not claim
that the current Broker implementation issues credentials.

The protected deployment and publishing jobs use different audiences and
roles. The fixtures include an authentic deployment identity at the Broker.
A trusted verifier supplies normalized authenticated claims and validity
times. The Broker holds the parent server-side. Provider requests, issued
children and replies are separate observations. Secrets are represented by
credential kinds and metadata. The parent-exposure check covers the modeled
publisher response. Cryptography, logs and memory contents are outside the
observation boundary.

## Fixtures and reproduction

- Independent exchange runs include up to two calls. The clock ranges from
  0 to 3. A sample token is valid from 0 inclusive to 2 exclusive, and every lifecycle fixture requests a two-tick child lifetime.
  The permission matrix also checks one-tick requests. Time may advance
  while either party waits. A late-born child can expire beyond the
  three-tick horizon. Expiration uses an exclusive upper bound. Production lifetimes and provider latency are unspecified.
- The designated bucket and an alternative bucket are symbols. The operation
  classes are read, list, put and other writes. The APT scope contains read
  and put only. An admin class exercises rejection. The example
  baseline and r2 allow the read preset, r1 also allows the write preset.
  These are synthetic reviewed policies. The operation classes include all
  rights in each represented preset, including operations a real publisher
  might never need. An exact put request exercises an unrepresentable subset.
- The federation cases use one reviewed deployment and one publisher request,
  with either allocatable version/deployment ID, an optional eligible bootstrap
  version and one representative edge. They include a first deployment with no
  selected version. L0 permits any previously selected
  release to be observed. At L1 and L2 each change in selection queues the
  new release. An edge observation consumes an outstanding selection or
  refreshes the current one. Repeated notifications for the same release
  coalesce. Routes can arrive out of order, including after restore. The
  model leaves convergence time and request duration open.
  The scope is authorization and handoff. Direct S3 operations, APT
  publication, parent revocation and destructive recovery are outside it.

From the repository root, use the [locked TLA+ tools][tools]. The first
argument to `check` is the configuration and the second is the root module.

```sh
m=src/private/app/cloudflare-worker-deployer/docs/models
c=src/private/app/r2-oidc-broker/docs/models
mise exec -- python eng/scripts/tla.py sany "$m"/*.tla
check() {
    mise run tla:tlc -- -workers 1 -fp 0 -config "$c/$1.cfg" "$m/$2.tla"
}
check Exchange BrokerExchangeProtocol
check FederatedWorkers WorkerFederation
check LateMintAfterRestore FederationChecks
```

The recorded Linux runs used TLC 2.19 from tla2tools 1.7.4, Temurin 25,
one worker, breadth-first search and fingerprint polynomial 0. The finite
runs disable terminal deadlock reporting. The safety specs allow stuttering.
The two progress checks fix the clock at tick 0 and dispatch to r1. They
assume fair per-call progress, a successful provider exchange whenever an
order is submitted and loss-free delivery of the publisher reply.
SANY checked all modules.

| Configuration      | Root module            | Result                                                                                                 | Distinct states |
| ------------------ | ---------------------- | ------------------------------------------------------------------------------------------------------ | --------------: |
| ExchangeSystem     | ExchangeContract       | Two abstract calls, scoped issuance and child-only replies                                             |           5,472 |
| Exchange           | BrokerExchangeProtocol | Two calls can interleave. Their orders, children and replies refine the exchange contract.             |           7,326 |
| ExchangeMixed      | BrokerExchangeProtocol | A publisher and a deployment identity use the same Broker. Only the publisher can submit.              |           1,708 |
| RestrictedParent   | BrokerExchangeProtocol | The parent permits only the read preset, including during a write-capable release.                     |           2,440 |
| ExchangeCompletion | BrokerExchangeProtocol | Under the progress assumptions both valid calls reach delivery.                                        |              49 |
| PublisherAdmission | ExchangePolicyChecks   | Claim classes and inclusive start/exclusive end, including an empty validity window                    |             768 |
| PermissionPresets  | ExchangePolicyChecks   | All operation subsets, two buckets, four lifetimes, three policies and an unknown policy               |           1,024 |
| ParentPresets      | ExchangePolicyChecks   | Same decision matrix with a read-only parent                                                           |           1,024 |
| ExactActionAtPort  | BrokerExchangeProtocol | Every fair run declines the put-only request and sends no child.                                       |               4 |
| FederatedSystem    | FederationContract     | Only activated or bootstrap releases reach the edge. Public update, issuance and response safety hold. |           6,644 |
| FederatedProtocol  | FederationProtocol     | Composed update and exchange ports refine the public system.                                           |          15,496 |
| FederatedWorkers   | WorkerFederation       | Both independent projections, both joint levels and role separation pass.                              |          27,192 |

Running the same faulty dispatch against just the independent project views
also succeeds in `WrongRouteLocally` (`FederationChecks`, 30,072 distinct
states). Both projects admit the projected histories. The joint
`WrongServingPolicy` case below rejects the mismatched serving revision
at dispatch.

## Counterexamples and witnesses

The following configurations intentionally stop at the named property. The
first five add a faulty transition. The others query reachability on
the original behavior using state or action properties that the witnesses disprove.

| Configuration            | Root module              | Expected violation and observation                                                                                                                                                   |
| ------------------------ | ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| StaleIdentity            | ExchangeControlChecks    | `ScopedIssuance`. A token valid at verification has expired by provider handoff. Skipping the second time check sends the order.                                                     |
| ExpandedScope            | ExchangeControlChecks    | `ScopedIssuance`. Rounding a put-only request up to the whole write preset exposes an overbroad order at handoff.                                                                    |
| ParentExposure           | ExchangeControlChecks    | `PrivateParent`. Changing the returned credential kind to parent is observable even if other metadata match.                                                                         |
| WrongServingPolicy       | FederationChecks         | `RefinesSystem`. Dispatch uses the selected control-plane revision while the edge still serves another release.                                                                      |
| PhantomBootstrap         | FederationContractChecks | `NoPhantomBootstrap`. The old route rule exposes an administrator bootstrap release after a first deployment even though that release was never selected.                            |
| ExactActionAtL0          | ExchangeContract         | `NeverIssued`. The public contract permits a child for put alone under a write-capable policy. Compare the successful ExactActionAtPort check.                                       |
| HeldSessionExpiry        | ExchangeControlChecks    | `NoHeldExpiry`. Time can reach expiry after a valid child has been delivered.                                                                                                        |
| MintAfterTokenExpiry     | ExchangeControlChecks    | `NoLateMint`. A valid order is handed off at tick 1. At tick 2 the OIDC token expires and the provider can mint the child.                                                           |
| LateMintAfterRestore     | FederationChecks         | `NoLateDelivery`. A write-capable edge accepts a call before restore. After both the controller and edge return to baseline, it submits the order, receives a child and delivers it. |
| OldGrantAfterRestore     | FederationChecks         | `RollbackRevokes`. A write child delivered before restore can still be usable after the edge returns to the read-only baseline.                                                      |
| DelayedRouteAfterRestore | FederationRouteWitness   | `NoDispatchAfterDelayedRoute`. r1 is activated and restored before the edge ever sees it. With baseline still selected, the delayed r1 reaches the edge and a new call pins r1.      |
| InitialFederationWitness | FederationChecks         | `NoInitialDelivery`. A first deployed release reaches the edge and completes a modeled exchange without an administrator bootstrap version.                                          |

The late-mint and delivered-grant witnesses record which calls were
pending or delivered at restore. The delayed-route witness records the
unseen, outstanding release at that same transition and clears the marker
at the next selection. It observes a new dispatch after the old release
reaches the edge while baseline is still selected. Usability examines the issued
scope, bucket and current time. These traces establish possibilities within
the model. The [exchange decision record][adr] identifies the recovery
semantics the owner may choose to strengthen. Implementation conformance,
provider behavior in a configured account and the actual lifetime of a
production credential require separate evidence.

## Local signing design

The [local signing decision](../adr/0002-local-apt-signing.md) adds an
alternative internal refinement. The preceding runs describe the hosted
baseline. Both use the same abstract exchange, serving policy, clocks and
routing fixtures. Only the APT action pair can reach the local signer.
The read policy remains a synthetic predecessor and cannot sign APT grants.

In [ExchangeLocalSigning][local], `Submit` observes the final identity check
and `Freeze` observes logical issue at that same tick. A tick between these
observations prevents issue. The split lets the existing abstract contract
observe each step. No provider call occurs. `Finish` records completion of
asynchronous signing and stutters at the abstract port. `Commit` needs a
signed result and enforces the original exclusive deadline. `Lose` allows
a failure or discarded result after logical issue. The model conservatively
reserves the grant before bytes exist. It does not infer that signing
succeeded from this reservation.

`LocalSafety` combines scoped issuance and child-only replies with checks
on the recorded target, action set, header and validity interval.
[LocalSigningFederation][joint] substitutes the local exchange transitions
in the existing deployment and edge composition. The symbolic target is
fixed. The model assumes verified parent configuration, correct cryptography
and fresh clock observations. It omits wire encoding, secret handling,
provider validation and actual revocation. A call index tracks provenance
even when two encoded sessions could be identical.

Use the same `check` function and pinned toolchain above. The Linux runs
used TLC 2.19, Temurin 25.0.5.1, one worker and fingerprint polynomial 0.
SANY checked all modules. For the two progress properties the clock stays
at zero, r1 serves each call and each enabled call progresses fairly
without signing or response failure.

| Configuration   | Root module            | Checked result                                                                         | Distinct states |
| --------------- | ---------------------- | -------------------------------------------------------------------------------------- | --------------: |
| LocalSigning    | ExchangeLocalSigning   | APT and read requests interleave safely and refine the exchange                        |           1,180 |
| LocalOverlap    | ExchangeLocalSigning   | Two concurrent APT calls preserve their respective grants and replies                  |           3,708 |
| LocalCompletion | ExchangeLocalSigning   | Both eligible APT calls eventually deliver                                             |              64 |
| LocalRestricted | ExchangeLocalSigning   | A read-only parent forces denial                                                       |               4 |
| LocalFederation | LocalSigningFederation | Local safety, role separation and all four exchange, update and joint projections hold |          29,952 |

Each row below must stop with the indicated violation. The first five
exercise faults in [ExchangeLocalChecks][faults]. The last four give
reachable histories of the design without faults. Each configuration runs
with the named root just like the successful checks above.

| Configuration | Root module            | Expected violation and observation                                                                                    |
| ------------- | ---------------------- | --------------------------------------------------------------------------------------------------------------------- |
| LocalStale    | ExchangeLocalChecks    | `ScopedIssuance` catches an expired publisher at capture.                                                             |
| LocalRebase   | ExchangeLocalChecks    | `LocalAuthority` catches a signer moving expiry from 2 to 3 on completion at 1.                                       |
| LocalBroaden  | ExchangeLocalChecks    | `LocalAuthority` catches a signed action set including list and other writes.                                         |
| LocalUnsigned | ExchangeLocalChecks    | `LocalAuthority` catches a reply before signing finishes.                                                             |
| LocalClock    | ExchangeLocalChecks    | `RefinesExchange` fails at the abstract next-step property when a missing time guard allows commit exactly at expiry. |
| LocalLate     | ExchangeLocalChecks    | `NoLateFinishDelivered` fails. Capture at 1 permits completion and delivery at OIDC expiry 2 while child expiry is 3. |
| LocalExpired  | ExchangeLocalChecks    | `NoExpiredLoss` fails. Completion at child expiry 2 can lead to loss.                                                 |
| LocalRestore  | LocalSigningFederation | `NoLateDelivery` fails. A pinned call can authorize and deliver after restore.                                        |
| LocalHeld     | LocalSigningFederation | `RollbackRevokes` fails. A child held before restore can remain usable.                                               |

[local]: ../../../cloudflare-worker-deployer/docs/models/ExchangeLocalSigning.tla
[faults]: ../../../cloudflare-worker-deployer/docs/models/ExchangeLocalChecks.tla
[joint]: ../../../cloudflare-worker-deployer/docs/models/LocalSigningFederation.tla
[models]: ../../../cloudflare-worker-deployer/docs/models/
[bindings]: ../../../../../../docs/governance/record-families.yaml
[update]: ../../../cloudflare-worker-deployer/docs/models/README.md
[adr]: ../adr/0001-publisher-exchange.md
[tools]: ../../../../../../docs/engineering/workspaces.md#tla
