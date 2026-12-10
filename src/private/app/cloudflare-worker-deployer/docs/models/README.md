# Checking the Broker deployment models

This suite checks the [Broker update tree](../../README.md#refinement-tree)
and the routine deployment behavior in the [Delivery Wave](../../../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker).
The modules sit in one directory so the repository SANY and TLC launchers
resolve both branches from the same source files. The Broker has its own
[interface and standalone check](../../../r2-oidc-broker/README.md).
The [exchange and federation checks](../../../r2-oidc-broker/docs/models/README.md)
use the same update modules and add serving-edge propagation and credential
exchange.

## What each edge checks

| Lower model               | Upper model                   | Projection or obligation                                                                                                                                                                                                                                       |
| ------------------------- | ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `DeploymentAdmission`     | `Permitted` in `UpdateValues` | `PolicyAgrees` compares the two decisions for every identity, target, revision, bundle and configuration in the decision fixture.                                                                                                                              |
| `DeployerSteps`           | `DeployerInterface`           | Project allowed calls, addressed activation commands and recorded successes. Verifying identity, pinning an upload reply and losing an activation response can stutter.                                                                                        |
| `BrokerVersions`          | `BrokerInterface`             | Look up selected, retained and activated IDs in the immutable version table. Changing the selected ID must match activation or operator restore.                                                                                                               |
| `UpdateProtocol`          | `BrokerUpdate`                | Keep the selected release, known-good releases, activation history and success records. Upload and send can stutter. Recording a success must match an actual activation for that call.                                                                        |
| `WorkerUpdateComposition` | `UpdateProtocol`              | Project both local states through their respective `View` mappings and retain the upload replies. Run the concrete actions, then check the mapped `Spec` as a temporal property. The main configuration also checks L0 and both component interfaces directly. |

The standalone and composed restore checks exercise the same contract on
their respective operator actions. Each other known-good target must be
enabled. For each exact argument, TLC also checks that no possible successor
selects a different version. Matching a successor to some legal restore
would discard the operator's requested target.

## Bounds and assumptions

- A trusted administrator provisions the Broker Worker resource, its scoped
  token and the Deployer. The model begins after that preparation; it does not
  model those provider operations. The Broker can initially have no selected
  version or known-good version. The Deployer can upload and activate the first
  reviewed version; the administrator designates a known-good version
  separately. Until then no version is available for restore. An independent
  bootstrap action also represents an already established Broker. A version
  means one immutable revision, bundle and configuration. At most one
  full-traffic version is selected at the control plane. There are two
  allocatable version IDs, two deployment IDs for job activations, and a
  separate bootstrap version.
- Each admitted job has one upload and one activation attempt. Jobs may
  overlap, including two jobs with the same source revision. A sent command
  can apply before or after its caller times out. Timeout ends reporting for
  that attempt. Operator recovery has its own authority. Its fresh deployment
  ID is hidden because it cannot serve as either job's success evidence.
- The standalone Deployer can be offered any well-shaped reply. Its state
  projection hides the input. The separate [port observer](DeployerPortChecks.tla)
  retains the exact input accepted at each bind and confirmation. `ExactOffers`
  compares that input with the caller, pinned version and resulting record.
  In the joint model, only actual uploads and activations can supply replies.
  The call tag represents trusted request/response association. The artifact
  on an observation represents the artifact bound to that immutable version.
  No Cloudflare field echoing a job ID or source revision is assumed.
- Signature and time validation, authentic claims, the review-to-bundle
  binding, service authorization and honest provider results are trusted
  boundaries. The activation history is an observer used for checking.
  Retention and binding compatibility hold for the modeled recovery interval.
  Request replays within one call, version pruning, parallel traffic splits,
  edge propagation, credential issuance and APT publication are outside these
  checks.
- Safety uses arbitrary interleavings and stuttering. Only the completion
  configurations assume loss-free operations and weak fairness for bootstrap
  and each job's enabled progress. The finite jobs can legitimately finish or
  all be rejected, so the configurations disable terminal deadlock reporting.

## Reproduce a check

From the repository root, use the [locked TLA+ tools](../../../../../../docs/engineering/workspaces.md#tla).
Each table gives the configuration and the root module to pass to TLC.

```sh
m=src/private/app/cloudflare-worker-deployer/docs/models
mise exec -- python eng/scripts/tla.py sany "$m"/*.tla
check() {
    mise run tla:tlc -- -workers 1 -fp 0 -config "$m/$1.cfg" "$m/$2.tla"
}
check Composition WorkerUpdateComposition
```

The recorded Linux runs used TLC 2.19 from `tla2tools` 1.7.4, Temurin 25,
breadth-first search, one worker and fingerprint polynomial 0. SANY passed all
modules. Each successful search below finished with an empty queue.

| Configuration     | Root module             | Checked behavior                                                                                                                                                                            | Distinct states |
| ----------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------: |
| Admission         | AdmissionChecks         | Independent truth-table agreement for 32 claim combinations, two targets and 18 candidate artifacts                                                                                         |           1,152 |
| System            | BrokerUpdate            | Approved activations and accurate reports in the public contract                                                                                                                            |             418 |
| Protocol          | UpdateProtocol          | The composition of the two interfaces refines L0                                                                                                                                            |             760 |
| Deployer          | DeployerPortChecks      | Two eligible calls, projected refinement, exact accepted offers and no success after loss                                                                                                   |             169 |
| DeployerMixed     | DeployerPortChecks      | One eligible call and one publisher. Only the eligible call can be authorized, with the same exact-offer and loss checks                                                                    |              13 |
| Broker            | BrokerVersions          | Independent version refinement, retention and exact selection of each requested known-good restore target                                                                                   |             770 |
| Composition       | WorkerUpdateComposition | Two different reviewed revisions, reply loss, all four refinement checks and operator recovery                                                                                              |           1,906 |
| InitialDeployment | WorkerUpdateComposition | No administrator bootstrap version; checks all four refinements, reply loss and that first activation does not automatically designate a known-good version.                                |             713 |
| InitialCompletion | WorkerUpdateComposition | With no administrator bootstrap, both authorized jobs eventually report in a loss-free fair run.                                                                                            |             383 |
| RepeatedRevision  | WorkerUpdateComposition | Two calls for identical content, unique deployment IDs and correlated reports                                                                                                               |           1,906 |
| RejectedInputs    | WorkerUpdateComposition | Eight ineligible requests, including a valid publisher job, self-target, substituted bundle and changed configuration. None are authorized or cause an upload, activation or success report |              16 |
| FairCompletion    | WorkerUpdateComposition | Both authorized jobs eventually obtain success records in the loss-free fair run                                                                                                            |           1,022 |
| MixedJobs         | WorkerUpdateComposition | An eligible job completes alongside an ineligible job requesting the very same artifact                                                                                                     |              66 |
| ForwardOnly       | WorkerUpdateComposition | One reviewed deployment, bootstrap and ordinary job steps including reply loss. The run checks L0 and L1 refinement without an operator restore.                                            |              46 |

The [HTTP example checker](../contracts/README.md#reproduce-the-checks) also
loads `UpdateHttpExamples` with the mapped deployment and exchange examples.

## Counterexamples and witnesses

The first two rows below run the **same altered protocol and inputs**, with
different specifications as properties. The first search passed. The second
stopped at a send that bound the other job's version. Every other row produced
the indicated counterexample. A parser error, timeout or unrelated violation
does not reproduce one of these results.

| Configuration            | Root module             | Expected result and observation                                                                                                                                                                          |
| ------------------------ | ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| SameBytesSystem          | UpdateControlChecks     | Pass, 6,166 distinct states. Two jobs upload identical bytes. Using the peer's version can still satisfy the L0 activation and reporting contract.                                                       |
| SameBytesProtocol        | UpdateControlChecks     | Fail `RefinesProtocol`. At send, the L1 interface requires this job's own upload reply.                                                                                                                  |
| IssuerOnly               | UpdateControlChecks     | Fail `AuthorizedUploads`. Accepting valid GitHub tokens on issuer alone admits an ineligible identity to upload.                                                                                         |
| UncheckedRequest         | UpdateControlChecks     | Fail `AuthorizedUploads`. Skipping target and artifact admission after authentication reaches a forbidden upload.                                                                                        |
| MisdirectedCommand       | UpdateControlChecks     | Fail `RefinesDeployer`. A valid request emits an activation command addressed to the Deployer itself.                                                                                                    |
| UncorrelatedUpload       | UpdateControlChecks     | Fail `RefinesSystem`. With distinct revisions, binding a peer's upload can activate the wrong bytes for the job.                                                                                         |
| SelectOnUpload           | UpdateControlChecks     | Fail `RefinesSystem`. The selected version changes without an activation or eligible restore.                                                                                                            |
| RevisionOnlyReceipt      | UpdateControlChecks     | Fail `ReportsMatchHistory`. Matching on source revision credits the second job with the first job's deployment ID.                                                                                       |
| UncheckedReplyVersion    | DeployerPortChecks      | Fail `ExactOffers`. The call and artifact match, but the accepted reply names v2 while the pinned and reported version is v1.                                                                            |
| SupersededReceiptWitness | UpdateControlChecks     | Fail `OnlyCurrentVersionReported` on the original protocol. A correct confirmation arrives after a different job's version has become current.                                                           |
| KnownGoodWitness         | UpdateControlChecks     | Fail `OnlyBootstrapCanBeRestored` on the original protocol. The operator marks a new version good, leaves it and can select it again.                                                                    |
| ForwardUnknown           | WorkerUpdateComposition | Fail `NoApplyAfterLostReply` during routine roll-forward. The provider applies the already submitted command after the job loses its reply.                                                              |
| RestoreRaceWitness       | RestoreRace             | Fail `RestoreFencesLostCalls` on the original protocol with a history observer. The operator restores the baseline with an earlier lost call still pending. That call then changes the selected version. |
| SwappedRestoreTarget     | UpdateControlChecks     | Fail `SwappedRestoreExact`. With v0 selected and v1 and v2 both known good, swapping the two requested destinations preserves enabledness but violates exact selection.                                  |
| InitialWitness           | WorkerUpdateComposition | Fail `NoInitialReport`. The trace uploads, activates and confirms the first reviewed version without an administrator bootstrap version.                                                                 |

In the restore-race trace the selected version changes from v1 to v0 to v2.
Call 2 was already sent and lost before the restore to v0. The
[observer](RestoreRace.tla) captures that fact at the restore transition. The
last step is the platform applying call 2, without any success report by call 2. This is a reachable execution of the model. The [decision record](../adr/0001-broker-update.md)
explains which stronger recovery guarantee would exclude it.
