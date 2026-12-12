# First R2 APT release consumption ledger

This is the initial, unconsumed ledger for the Broker-backed
[first-release protocol](r2-apt-first-release.md). It grants no effects. Start
only after the applicable Delivery Wave and reviewed protocol are accepted on
`main`. The running ledger is the copy on the repository branch
`operations/r2-apt-first-release-ledger`, not the initial zero values on
`main`. After both prerequisites are accepted, initialize that branch from
`main` only if neither the branch nor its initialization marker exists, and record its initial commit and
branch link in the description of [#2337](https://github.com/hcoona/three/pull/2337)
before any effect. Never delete or rewrite the branch. Every session fetches
and reads its latest remote state and the initialization marker before
spending; a missing, inaccessible, unexpectedly reverted or divergent running
branch after initialization means the balance is unknown and work must stop.
Reconcile a branch without its marker, or without the marked initial commit
in its ancestry, before spending or migrating its accounting.
If the branch is already initialized, update it by fast-forward to adopt this
protocol's accounting while retaining the original marker and every prior
charge. Adopt the revised provisioning categories without resetting their
total.
Do not put private identifiers, credential values, private paths or raw
sensitive diagnostics in this record.

Before each bounded effect, charge its start as a unique `pending` operation,
commit the sanitized entry and push the branch by fast-forward; start the
effect only after the remote acknowledges that commit. Never force-push. A
concurrent non-fast-forward failure stops the session before its effect. No
new independent mutation may start while any operation is pending; first
record its known outcome or safely reconcile it. A crash after charging leaves
the attempt consumed and its outcome unknown until reconciled, not eligible
for automatic replay. Failed, partial and ambiguous starts count.

Each pair of concurrent conditional-create or conditional-replacement requests
forms one pending batch with two unique request IDs and both attempts charged
before either is sent. A definitive 429 may be retried once within that batch
after charging the follow-up; never replay an ambiguous request. A release
dispatch is one pending batch with its complete byte and cost reservation; it
may run the native publisher once per needed suite, sequentially, with internal
conditional reconciliation governed by the existing release contract rather
than individual ledger pushes. A failed or ambiguous invocation stops later
suites. Local child signing does not submit a provider mutation. Revoke and
replace the parent as separate charged operations. A protected Broker deployment is a
separate pending batch within the provisioning allowance. Reserve all possible
upload, activation and transport replay attempts before submitting it.
For each protected deployment using the temporary job-scoped artifact lookup,
reserve the Deployer version staging and selection in that same batch. They
are dependent effects performed while the job is held for approval. Record
distinct start claims and settle or reconcile all dependent effects before
starting a separate batch.
These records do not
make Git and an external effect atomic or guarantee exactly-once execution.
Retain the finished branch and incorporate its sanitized ledger with the
evidence before retiring the Wave.

| Bounded effect                                                 | Charged | Ceiling |
| -------------------------------------------------------------- | ------: | ------: |
| Provisioning/configuration mutation attempts                   |       109 |      120 |
| Probe object mutation attempts, including cleanup              |       17 |      18 |
| Of those, attempts reserved for deleting the four probe keys   |       4 |       4 |
| Probe-specific cache purge requests                            |       1 |       1 |
| Owner-instructed Official release dispatches                   |       1 |       1 |
| Operator-run charges and first-month storage reservations, USD |       4.90 |       5 |
| Retained and reserved bucket bytes                             |       8.563 | 250 MiB |
| Retained and reserved local archive bytes                      |       8.722 | 250 MiB |

The accepted Wave owns the effect scope and ceilings; this table mirrors them
for accounting. Stop if the table and the accepted Wave differ. The
[protocol](r2-apt-first-release.md) specifies retry, stop and cleanup
procedures. A spent dispatch cannot be recovered by rerunning the job or
issuing another dispatch. Append sanitized dated entries with the operation
class and outcome as work proceeds; if an outcome remains unknown, say so
without assuming it failed.

Before any upload, inventory confirmed retained bytes and reserve a conservative
upper bound for every object that the operation may add, including a partial or
ambiguous upload. For the workflow dispatch, bound the three original DEBs and
all indexes and signed pointers it can emit before charging the reservation.
Stop if that bound cannot be established or confirmed bytes plus reservations
would exceed the ceiling. Replace a reservation with confirmed object size
only after observing the outcome; count an unknown outcome at its full reserved
size. Release bytes only after deletion or non-creation is confirmed. Record
the reconciliation and the running byte balance with each dated entry.
Before copying to the local archive, likewise reserve its maximum retained
bytes; count a partial or unknown copy at the full reservation and release
that reservation only after non-creation or deletion is confirmed.

For the Wave's operator-run cost ceiling, account for both incurred and
committed incremental provider charges, including a conservative bound for
unbilled or in-flight usage. Use the greater of attributable metered billing
and a conservative estimate at current provider list prices without assuming a
free allowance. Reserve the upper bound before each operation, then reconcile
it without counting the same charge twice. Include one month's storage for
retained objects. If an operation's maximum cost cannot be bounded or the
balance is unknown, stop instead of treating a forecast as an actual charge.
Third-party public traffic is not covered by this ceiling.

## Running entries

- 2026-12-11T04:58:05+00:00 `cf-apt-oauth-profile` `pending` — Request an isolated Cloudflare operator session for R2 and APT zone administration
- 2026-12-11T05:00:40+00:00 `cf-apt-oauth-profile` `outcome` — Interactive authorization timed out without a usable named profile. Previous Cloudflare session lacks R2, DNS and cache permissions. No cloud resource mutation was issued.
- 2026-12-11T05:56:58+00:00 `r2-free-plan-stop` — The owner requires a free plan without usage-based billing. The named operator profile verified the account and zone, observed no DNS record for the APT hostname, and received HTTP 403 with Cloudflare error 10042 when listing R2 buckets. Stop the R2 first-release campaign before subscription activation or resource provisioning. No Cloudflare resource, Azure resource, signing secret, or release dispatch was created. [Cloudflare R2 subscription terms](https://developers.cloudflare.com/changelog/post/2026-11-25-activate-pay-as-you-go-cli-mcp/).
- 2026-12-11T06:03:33+00:00 `cf-r2-dedicated-bucket` `pending` — The owner manually enabled R2 and authorized resumption. Readback confirmed the Free zone, an empty R2 account and the vacant APT hostname. Reserve a Standard Class A and Class B billing unit and two storage units for the existing first-release ceiling.
- 2026-12-11T06:04:47+00:00 `cf-r2-dedicated-bucket` `outcome` — Cloudflare confirmed creation of the dedicated Standard bucket in the default jurisdiction. No objects were uploaded. The campaign cost reserve and prior charges remain in place.
- 2026-12-11T06:04:53+00:00 `cf-apt-domain-attachment` `pending` — Attach only the designated public APT hostname to the dedicated bucket using the named operator session
- 2026-12-11T06:06:20+00:00 `cf-apt-domain-attachment` `outcome` — Cloudflare accepted the designated hostname attachment. An initial local check stopped before any request because the inventory response omitted a property. Readback from the exact bucket confirmed default jurisdiction and Standard storage. Managed r2.dev access was disabled.
- 2026-12-11T06:06:26+00:00 `cf-apt-host-cache-rules` `pending` — Create the hostname-scoped rules for fresh signed release pointers and immutable APT objects with no negative caching
- 2026-12-11T06:07:19+00:00 `cf-apt-host-cache-rules` `outcome` — Cloudflare accepted both rules scoped to the designated APT hostname. Signed release pointers bypass edge cache. Immutable package and By-Hash responses honor origin cache headers and edge 404 responses are not stored.
- 2026-12-11T06:09:13+00:00 `cf-apt-parent-token` `pending` — Issue one expiring R2 parent token restricted to the dedicated APT bucket after verifying the private Broker baseline
- 2026-12-11T06:10:58+00:00 `cf-apt-parent-token` `outcome` — Cloudflare rejected the parent request with HTTP 400. The account token inventory independently confirmed zero tokens with the reserved name. The failed attempt remains charged.
- 2026-12-11T06:11:04+00:00 `cf-apt-parent-token-seconds` `pending` — Repeat only the reconciled parent operation with whole-second UTC expiry in the documented format
- 2026-12-11T06:12:10+00:00 `cf-apt-parent-token-seconds` `outcome` — Provider issued one parent and independent readback confirmed active status, expiry and one bucket-specific write role. No other bucket, product or zone rights were assigned.
- 2026-12-11T06:12:16+00:00 `cf-apt-action-probe-session` `pending` — Request a 15-minute operator probe child with the production action shape and no path restriction after TLS activation
- 2026-12-11T06:13:33+00:00 `cf-apt-action-probe-session` `outcome` — Cloudflare returned HTTP 403 and error 10000 when the bucket-scoped parent authenticated to the hosted issuer. The same parent succeeded against the S3 endpoint and returned NoSuchKey for a known absent synthetic pointer. The public HTTPS pointer also returned 404. No child credentials were issued or objects written. Stop hosted issuance pending the owner decision.
- 2026-12-11T06:16:58+00:00 `cf-apt-parent-auth-control` `pending` — Compare authentication using the same non-issuable empty request to the exact hosted credential endpoint with the verified R2 parent
- 2026-12-11T06:17:29+00:00 `cf-apt-parent-auth-control` `outcome` — The parent received HTTP 403 and authentication error 10000 for the non-issuable empty request. No credential was issued.
- 2026-12-11T06:17:34+00:00 `cf-apt-operator-auth-control` `pending` — Send the same non-issuable empty request to the same endpoint using the signed-in Cloudflare operator profile
- 2026-12-11T06:18:35+00:00 `cf-apt-operator-auth-control` `outcome` — For the same non-issuable request the isolated cf OAuth session passed endpoint authentication and reached request validation, returning HTTP 400 and code 10040. No credential was issued.
- 2026-12-11T06:18:39+00:00 `cf-apt-operator-action-control` `pending` — Use the isolated cf OAuth session for one 60-second diagnostic child restricted to one synthetic pointer. Compare only reads inside and outside that path. No upload or delete is permitted in this diagnostic.
- 2026-12-11T06:19:28+00:00 `cf-apt-operator-action-control` `outcome` — The cf OAuth authenticated request returned HTTP 200 with an action-list child restricted to one synthetic path. Authorized S3 read returned 404 NoSuchKey. The second synthetic path returned 403 AccessDenied. No object was written or deleted. The short-lived child was discarded. The staged parent secret was removed and only its private identity and expiry were retained.
- 2026-12-11T06:26:00+00:00 `azure-apt-only-whatif` `pending` — Queue one OIDC What-If validation on the reviewed infrastructure topic branch with the Deploy stage explicitly skipped and no Azure resource changes
- 2026-12-11T06:28:15+00:00 `azure-apt-only-whatif` `outcome` — OIDC validation run 750 succeeded. What-If predicted one publisher identity, one federated credential and two secret-scoped grants. The preexisting vault is ignored. Deploy was skipped and no Azure resources were changed.
- 2026-12-11T06:28:47+00:00 `github-apt-environment` `pending` — Create the dedicated protected APT publication Environment with the repository owner as required reviewer and custom deployment branch policies
- 2026-12-11T06:29:09+00:00 `github-apt-environment` `outcome` — GitHub created the dedicated APT Environment and returned the owner as its only required reviewer. Custom branch policy is active and the main-only rule is configured separately.
- 2026-12-11T06:29:14+00:00 `github-apt-main-policy` `pending` — Restrict the new APT Environment to the main branch with no tag policy
- 2026-12-11T06:30:06+00:00 `github-apt-main-policy` `outcome` — GitHub readback confirmed exactly one deployment branch policy for main and the previously confirmed owner reviewer remains required.
- 2026-12-11T06:31:50+00:00 `azure-apt-signing-secret-upload` `pending` — Reserve the three one-time owner Azure CLI writes for the dedicated signing key, passphrase and revocation certificate in the designated existing vault. Existing secret names are a stop condition.
- 2026-12-11T06:53:00+00:00 `azure-apt-signing-secret-upload` `outcome` — All three designated secret writes succeeded. Readback matched each staged file byte for byte and the stored key and passphrase passed the signing preflight against the independently published public key.
- 2026-12-11T06:53:54+00:00 `github-apt-signing-public-key` `pending` — Create the previously absent non-secret APT publication setting APT SIGNING PUBLIC KEY
- 2026-12-11T06:54:01+00:00 `github-apt-signing-public-key` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-11T06:54:06+00:00 `github-apt-signing-fingerprint` `pending` — Create the previously absent non-secret APT publication setting APT SIGNING FINGERPRINT
- 2026-12-11T06:54:13+00:00 `github-apt-signing-fingerprint` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-11T06:54:19+00:00 `github-apt-r2-account-id` `pending` — Create the previously absent non-secret APT publication setting APT R2 ACCOUNT ID
- 2026-12-11T06:54:26+00:00 `github-apt-r2-account-id` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-11T06:54:33+00:00 `github-apt-r2-bucket` `pending` — Create the previously absent non-secret APT publication setting APT R2 BUCKET
- 2026-12-11T06:54:40+00:00 `github-apt-r2-bucket` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-11T06:54:50+00:00 `azure-apt-publisher-deployment` `pending` — Reserve the APT-only OIDC pipeline submission, one resource group deployment and the four narrowly scoped resources. The Personal deployment remains gated by Azure DevOps owner approval.
- 2026-12-11T08:05:33+00:00 `azure-apt-publisher-deployment` `outcome` — The superseded APT-only run was cancelled at the protected deployment gate after What-If. The deployment stage never started and its original reservations remain charged.
- 2026-12-11T08:15:17+00:00 `azure-apt-publisher-deployment-reconciliation` — Azure DevOps run 754 completed as canceled before its deployment stage. Keep the started pipeline submission charged and release five reservations for ARM requests that did not start. The original records are retained.
- 2026-12-11T08:15:35+00:00 `azure-apt-full-deployment` `pending` — Reserve the APT share of the protected full deployment including the pipeline submission, one nested APT deployment and its four resources.
- 2026-12-11T18:04:43+00:00 `azure-apt-full-deployment` `outcome` — Full deployment run 760 reached ARM and failed with InvalidDeploymentLocation on a legacy nested deployment name. The subscription deployment record did not advance. Azure readback found neither the APT deployment record nor its managed identity.
- 2026-12-11T18:05:38+00:00 `azure-apt-full-deployment-reconciliation` — Keep the pipeline submission and rejected ARM request charged. Release four resource reservations because ARM rejected the deployment before its record advanced and Azure confirmed the APT module and identity are absent.
- 2026-12-11T18:08:39+00:00 `azure-apt-full-deployment-after-location-fix` `pending` — Reserve the APT share of one full deployment on the merged location fix. ARM validation and What-If run before the protected deployment stage.
- 2026-12-11T23:10:24+00:00 `azure-apt-full-deployment-after-location-fix` `outcome` — Azure full deployment run 763 succeeded. Azure readback confirmed the root and renamed Sure Lab deployment records, the exact GitHub federation and the two scoped signing secret read grants.
- 2026-12-11T23:10:45+00:00 `github-apt-azure-client-id` `pending` — Create the previously absent non-secret APT publication setting APT AZURE CLIENT ID
- 2026-12-11T23:10:52+00:00 `github-apt-azure-client-id` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-11T23:11:05+00:00 `github-apt-azure-tenant-id` `pending` — Create the previously absent non-secret APT publication setting APT AZURE TENANT ID
- 2026-12-11T23:11:12+00:00 `github-apt-azure-tenant-id` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-11T23:11:21+00:00 `github-apt-azure-subscription-id` `pending` — Create the previously absent non-secret APT publication setting APT AZURE SUBSCRIPTION ID
- 2026-12-11T23:11:28+00:00 `github-apt-azure-subscription-id` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-11T23:11:37+00:00 `github-apt-azure-key-vault` `pending` — Create the previously absent non-secret APT publication setting APT AZURE KEY VAULT
- 2026-12-11T23:11:44+00:00 `github-apt-azure-key-vault` `outcome` — GitHub readback exactly matched the approved non-secret publication input.
- 2026-12-12T00:55:02+00:00 `cf-apt-revoke-old-parent` `pending` — Reserve one guarded revocation of the verified old APT bucket parent
- 2026-12-12T00:55:08+00:00 `cf-apt-revoke-old-parent` `outcome` — The verified old parent was revoked and the isolated operator independently confirmed its removal from the account token inventory
- 2026-12-12T00:55:26+00:00 `cf-apt-create-local-parent` `pending` — Reserve one replacement APT bucket parent issuance and its possible transport replay
- 2026-12-12T00:55:35+00:00 `cf-apt-create-local-parent` `outcome` — Issued the single replacement parent and independently verified the exact bucket only policy and its expiry
- 2026-12-12T00:55:46+00:00 `probe-4be250af6401942d-create-race` `pending` — Reserve 2 synthetic conditional PUT request starts
- 2026-12-12T00:55:52+00:00 `probe-4be250af6401942d-create-race` `outcome` — Observed HTTP 412 and 200
- 2026-12-12T00:55:58+00:00 `probe-4be250af6401942d-replace` `pending` — Reserve 1 synthetic conditional PUT request starts
- 2026-12-12T00:56:04+00:00 `probe-4be250af6401942d-replace` `outcome` — Observed HTTP 200
- 2026-12-12T00:56:10+00:00 `probe-4be250af6401942d-stale` `pending` — Reserve 1 synthetic conditional PUT request starts
- 2026-12-12T00:56:16+00:00 `probe-4be250af6401942d-stale` `outcome` — Observed HTTP 412
- 2026-12-12T00:56:22+00:00 `probe-4be250af6401942d-replace-race` `pending` — Reserve 2 synthetic conditional PUT request starts
- 2026-12-12T00:56:28+00:00 `probe-4be250af6401942d-replace-race` `outcome` — Observed HTTP 412 and 200
- 2026-12-12T00:56:35+00:00 `probe-4be250af6401942d-write-by-hash` `pending` — Reserve 1 synthetic conditional PUT request starts
- 2026-12-12T00:56:41+00:00 `probe-4be250af6401942d-write-by-hash` `outcome` — Observed HTTP 200
- 2026-12-12T00:56:48+00:00 `probe-4be250af6401942d-write-pool` `pending` — Reserve 1 synthetic conditional PUT request starts
- 2026-12-12T00:56:53+00:00 `probe-4be250af6401942d-write-pool` `outcome` — Observed HTTP 200
- 2026-12-12T00:57:00+00:00 `probe-4be250af6401942d-deny-delete` `pending` — Reserve 1 synthetic DELETE request starts
- 2026-12-12T00:57:06+00:00 `probe-4be250af6401942d-deny-delete` `outcome` — Observed HTTP 403
- 2026-12-12T00:57:12+00:00 `probe-4be250af6401942d-pointer-create` `pending` — Reserve 1 synthetic conditional PUT request starts
- 2026-12-12T00:57:18+00:00 `probe-4be250af6401942d-pointer-create` `outcome` — Observed HTTP 200
- 2026-12-12T00:57:24+00:00 `probe-4be250af6401942d-pointer-replace` `pending` — Reserve 1 synthetic conditional PUT request starts
- 2026-12-12T00:57:30+00:00 `probe-4be250af6401942d-pointer-replace` `outcome` — Observed HTTP 200
- 2026-12-12T00:58:28+00:00 `probe-4be250af6401942d-cleanup-by-hash` `pending` — Reserve 1 synthetic cleanup DELETE request starts
- 2026-12-12T00:58:34+00:00 `probe-4be250af6401942d-cleanup-by-hash` `outcome` — Observed HTTP 204
- 2026-12-12T00:58:41+00:00 `probe-4be250af6401942d-cleanup-cas` `pending` — Reserve 1 synthetic cleanup DELETE request starts
- 2026-12-12T00:58:47+00:00 `probe-4be250af6401942d-cleanup-cas` `outcome` — Observed HTTP 204
- 2026-12-12T00:58:53+00:00 `probe-4be250af6401942d-cleanup-pointer` `pending` — Reserve 1 synthetic cleanup DELETE request starts
- 2026-12-12T00:58:59+00:00 `probe-4be250af6401942d-cleanup-pointer` `outcome` — Observed HTTP 204
- 2026-12-12T00:59:05+00:00 `probe-4be250af6401942d-cleanup-pool` `pending` — Reserve 1 synthetic cleanup DELETE request starts
- 2026-12-12T00:59:11+00:00 `probe-4be250af6401942d-cleanup-pool` `outcome` — Observed HTTP 204
- 2026-12-12T00:59:27+00:00 `probe-clean-cache` `pending` — Reserve one single start purge for both cached immutable synthetic objects
- 2026-12-12T00:59:33+00:00 `probe-clean-cache` `outcome` — Cloudflare confirmed the single purge restricted to the two cached synthetic URLs after all four origin objects were verified absent
- 2026-12-12T00:59:56+00:00 `probe-live-archive` `pending` — Reserve private archive space for sanitized live R2 probe evidence
- 2026-12-12T01:00:02+00:00 `probe-live-archive` `outcome` — Archived sanitized R2 controls and verified both synthetic immutable URLs returned 404 after the single purge
- 2026-12-12T01:53:59+00:00 `clock-stage-deployer-profile` `pending` — Reserve a single diagnostic Deployer profile upload and possible replay
- 2026-12-12T01:54:07+00:00 `clock-stage-deployer-profile` `outcome` — Staged one non serving Deployer version with the exact original module and inherited account and token bindings
- 2026-12-12T01:54:11+00:00 `clock-activate-deployer-profile` `pending` — Reserve activation of the independently verified diagnostic Deployer profile and possible replay
- 2026-12-12T01:55:07+00:00 `clock-activate-deployer-profile` `outcome` — Activated verified diagnostic profile with the exact Deployer module and existing inherited secrets
- 2026-12-12T01:55:12+00:00 `clock-github-profile-fingerprint` `pending` — Reserve updating the paired GitHub fingerprint for the diagnostic profile
- 2026-12-12T01:55:18+00:00 `clock-github-profile-fingerprint` `outcome` — Independently verified the GitHub fingerprint matches the active diagnostic profile
- 2026-12-12T01:55:23+00:00 `clock-protected-diagnostic-deploy` `pending` — Reserve the upload and activation for the single credential free Broker diagnostic through the protected Deployer
- 2026-12-12T02:21:03+00:00 `clock-protected-diagnostic-deploy` `outcome` — The protected request returned HTTP 403. Independent readback found no recent Broker upload and the original private version stayed selected. Both route flags remain disabled
- 2026-12-12T02:37:02+00:00 `clock-diagnostic-denial-control` `pending` — Reserve a protected diagnostic activation attempt after confirming the earlier denial uploaded no version
- 2026-12-12T02:41:38+00:00 `clock-diagnostic-denial-control` `outcome` — Same bearer control was rejected at OIDC identity admission. Readback verified no Broker upload or activation and both routes closed. GitHub API confirms the repository uses immutable subject claims
- 2026-12-12T03:13:02+00:00 `clock-stage-immutable-subject` `pending` — Reserve one single start upload for the exact immutable Deployer subject and preserved bound code and token
- 2026-12-12T03:13:14+00:00 `clock-stage-immutable-subject` `outcome` — Retained the prior serving version and staged the reviewed immutable subject with pinned existing credential references
- 2026-12-12T03:13:19+00:00 `clock-activate-immutable-subject` `pending` — Reserve one single start activation after exact immutable subject and code version readback
- 2026-12-12T03:13:30+00:00 `clock-activate-immutable-subject` `outcome` — Active Deployer readback confirmed the exact immutable subject and unchanged Worker code and inherited credentials
- 2026-12-12T03:13:36+00:00 `clock-github-immutable-fingerprint` `pending` — Reserve updating the paired GitHub profile fingerprint after the exact subject repair
- 2026-12-12T03:13:43+00:00 `clock-github-immutable-fingerprint` `outcome` — Verified the GitHub fingerprint matches the active diagnostic profile after the exact subject repair
- 2026-12-12T03:13:48+00:00 `clock-diagnostic-after-subject-rebind` `pending` — Reserve the protected diagnostic upload and activation after exact subject readback
- 2026-12-12T03:19:35+00:00 `clock-diagnostic-after-subject-rebind` `outcome` — Protected deployment returned HTTP 503 after the immutable subject repair. Independent readback showed no new Broker version or activation and both routes remain closed
- 2026-12-12T03:23:35+00:00 `azure-immutable-publisher-federation` `pending` — Reserve the APT share of full OIDC Azure deployment after the temporary Sure Lab rule disappeared. The existing production Environment remains protected
- 2026-12-12T03:36:08+00:00 `azure-immutable-publisher-federation` `outcome` — Production pipeline 773 succeeded after owner-delegated approval. Azure readback confirmed the exact immutable GitHub environment subject, unchanged issuer and audience, and two secret-scoped read grants.
- 2026-12-12T04:06:04+00:00 `artifact-diagnostic-stage` `pending` — Reserve one guarded staging upload with verified original bytes and inherited secret references
- 2026-12-12T04:06:15+00:00 `artifact-diagnostic-stage` `outcome` — Verified candidate bytes and original bindings, prior version still selected
- 2026-12-12T04:06:20+00:00 `artifact-diagnostic-select` `pending` — Reserve one guarded selection of the reviewed temporary diagnostic version
- 2026-12-12T04:06:31+00:00 `artifact-diagnostic-select` `outcome` — Verified temporary diagnostic version selected with unchanged settings and previews closed
- 2026-12-12T04:06:36+00:00 `artifact-diagnostic-protected` `pending` — Reserve one protected clock diagnostic attempt including the Broker upload and activation
- 2026-12-12T04:08:59+00:00 `artifact-diagnostic-protected` `outcome` — Protected run 48928876989 reached GitHub artifact lookup and reported upstream HTTP 403 with a rate-limit signal. Readback confirmed no Broker upload or activation and both Broker routes remained closed.
- 2026-12-12T04:09:04+00:00 `artifact-diagnostic-restore` `pending` — Reserve restoring the previously selected Deployer version after the protected diagnostic
- 2026-12-12T04:09:16+00:00 `artifact-diagnostic-restore` `outcome` — Verified original Deployer selection, unchanged version and settings, and closed previews. Deleted the one-use local decryption key.
- 2026-12-12T05:04:05+00:00 `owner-provisioning-ceiling-increase` — Adopt the owner-approved 120-attempt ceiling and dependent temporary deployment accounting. Retain all 68 existing charges and all other limits.
- 2026-12-12T05:04:15+00:00 `temp-auth-clock-protected` `pending` — Reserve the reviewed run specific Deployer staging and selection plus protected Broker upload and activation
- 2026-12-12T05:08:26+00:00 `temp-auth-clock-protected` `outcome` — Protected Broker run 48934192648 did not succeed. Readback confirmed the private Broker baseline and no candidate upload. Reserved attempts retained.
- 2026-12-12T05:08:31+00:00 `temp-auth-restore-deployer` `pending` — Reserve selecting the original token free Deployer after the terminal protected attempt
- 2026-12-12T05:08:41+00:00 `temp-auth-restore-deployer` `outcome` — Verified original token free Deployer selected, Broker routes closed and prior profile fingerprint unchanged.
- 2026-12-12T06:30:42+00:00 `trace-oidc-protected-control` `pending` — Reserve one guarded Deployer trace enable and one guarded restore in the dependent protected OIDC control batch
- 2026-12-12T06:31:23+00:00 `trace-oidc-protected-control` `outcome` — Protected read only OIDC control 48941944640 reached terminal state. Verified original Deployer trace settings and closed Broker routes.
- 2026-12-12T06:47:40+00:00 `trace-oidc-recovery-control` `pending` — Reserve one guarded Deployer trace enable and one guarded restore in the dependent protected OIDC control batch
- 2026-12-12T06:48:16+00:00 `trace-oidc-recovery-control` `outcome` — Protected read only OIDC control 48943472096 reached terminal state. Verified original Deployer trace settings and closed Broker routes.
- 2026-12-12T18:32:32+00:00 `clock-normal-control-20261212` `pending` — Reserve one reviewed protected clock diagnostic upload and activation under the existing Deployer profile
- 2026-12-12T18:36:02+00:00 `clock-normal-control-20261212` `outcome` — Protected clock run 49010585277 returned Deployer HTTP 503 before upload. Readback confirmed the private Broker baseline and both routes closed.
- 2026-12-12T18:53:23+00:00 `corrected-auth-clock-protected` `pending` — Reserve the reviewed run specific Deployer staging and selection plus protected Broker upload and activation
- 2026-12-12T18:56:32+00:00 `corrected-auth-clock-protected` `outcome` — Protected Broker run 49012733631 succeeded and the selected Worker bytes and settings matched the reviewed receipt. Run specific authentication ended with the job.
- 2026-12-12T18:57:10+00:00 `corrected-auth-open-clock` `pending` — Reserve opening only the exact primary Broker clock diagnostic route after independent UTC reference
- 2026-12-12T18:57:21+00:00 `corrected-auth-open-clock` `outcome` — Verified the exact credential free diagnostic and opened only its primary route.
- 2026-12-12T18:57:27+00:00 `corrected-auth-close-clock` `pending` — Reserve immediate closure of the credential free Broker clock route
- 2026-12-12T18:57:37+00:00 `corrected-auth-close-clock` `outcome` — Verified both Broker routes closed after the clock diagnostic window.
- 2026-12-12T18:57:47+00:00 `corrected-auth-exchange-secret` `pending` — Reserve staging the R2 parent secret in one non serving Broker version
- 2026-12-12T18:57:58+00:00 `corrected-auth-exchange-secret` `outcome` — Verified the non serving secret binding and preserved the selected credential free Broker.
- 2026-12-12T18:58:09+00:00 `corrected-auth-exchange-fingerprint` `pending` — Reserve setting the non secret paired fingerprint for the reviewed exchange profile
- 2026-12-12T18:58:16+00:00 `corrected-auth-exchange-fingerprint` `outcome` — Verified the paired GitHub exchange profile fingerprint while the Broker route remained closed.
- 2026-12-12T18:58:29+00:00 `corrected-auth-exchange-protected` `pending` — Reserve the reviewed run specific Deployer staging and selection plus protected Broker upload and activation
- 2026-12-12T19:01:28+00:00 `corrected-auth-exchange-protected` `outcome` — Protected Broker run 49013238124 succeeded and the selected Worker bytes and settings matched the reviewed receipt. Run specific authentication ended with the job.
- 2026-12-12T19:01:38+00:00 `corrected-auth-clean-stage` `pending` — Reserve the original Deployer module with the verified exchange profile and no temporary run binding
- 2026-12-12T19:01:50+00:00 `corrected-auth-clean-stage` `outcome` — Verified original token free Deployer module and reviewed exchange profile with existing Cloudflare credentials.
- 2026-12-12T19:01:55+00:00 `corrected-auth-clean-select` `pending` — Reserve the original Deployer module with the verified exchange profile and no temporary run binding
- 2026-12-12T19:02:08+00:00 `corrected-auth-clean-select` `outcome` — Verified original token free Deployer module and reviewed exchange profile with existing Cloudflare credentials.
- 2026-12-12T19:06:45+00:00 `corrected-auth-open-exchange` `pending` — Reserve making only the restored token free verified Broker exchange primary route reachable
- 2026-12-12T19:06:57+00:00 `corrected-auth-open-exchange` `outcome` — Verified Broker exchange primary is enabled and previews remain disabled after temporary Deployer rollback.
- 2026-12-12T19:07:03+00:00 `corrected-auth-apt-broker-origin` `pending` — Reserve the non secret APT Broker primary origin configuration after exact hosted verification
- 2026-12-12T19:07:09+00:00 `corrected-auth-apt-broker-origin` `outcome` — Verified the publisher origin matches the approved HTTPS Broker primary after temporary code removal.
- 2026-12-12T19:08:12+00:00 `official-r2-apt-first-release-20261212` `pending` — Reserve one official publish dispatch and 128 MiB each for bucket and private archive. Existing 4.90 USD reserve covers one standard Class A unit one Class B unit and two monthly storage units. Retain all prior charges.
- 2026-12-12T20:49:43+00:00 `official-r2-apt-first-release-20261212` `outcome` — One official release and three fresh installations verified. Origin inventory has 8968001 bytes. Archive has 9086042 bytes plus 38159 bytes reserved for final ledger. Recovery reference reserve retained. Previous charges and the 4.90 USD cost reserve remain unchanged.
- 2026-12-12T20:50:01+00:00 `cf-apt-oauth-cleanup` `pending` — Reserve one revocation for the isolated temporary Cloudflare operator session after release and inventory checks. Preserve the default login and all existing reservations.
- 2026-12-12T20:51:05+00:00 `cf-apt-oauth-cleanup` `outcome` — One OAuth revocation request returned HTTP 200. The temporary profile is absent and the default credential is unchanged. Both storage balances retain the final ledger and reference allowance. No further release dispatch remains.
- 2026-12-12T21:58:54+00:00 `rotate-disable` `pending` — Owner approved replacing the expiring parent under PR 2438. Preserve 96 prior provisioning and 15 probe starts. Free plan unchanged, 4.90 USD reserve retained. Verified matching active parent, bucket policy, Workers, candidate bytes, profile, GitHub gate and idle jobs. Disable the old parent reversibly.
- 2026-12-12T21:59:20+00:00 `rotate-disable` `outcome` — Confirmed the pinned expiring parent is disabled, retains its original expiry and exact policy, and its replacement is absent.
- 2026-12-12T21:59:25+00:00 `rotate-create` `pending` — Create one new account parent without preset expiration and with the same single role on the same dedicated APT bucket only.
- 2026-12-12T21:59:43+00:00 `rotate-create` `outcome` — Readback confirmed the unique replacement is active with no expiration and exactly the dedicated bucket item role. Its predecessor remains disabled. Kept only derived S3 material for the isolated verification and binding.
- 2026-12-12T21:59:48+00:00 `rotate-probe-put` `pending` — One conditional write under a fresh synthetic path outside repository content, under 1 KiB within retained allowance. Verify read, digest, list denial and key absence first. Two remaining attempts held for cleanup.
- 2026-12-12T22:00:27+00:00 `rotate-probe-put` `outcome` — Verified the signed 4200 second local child and exact two actions. The qualified DEB matched on GET 200 and ListObjectsV2 returned 403 AccessDenied. Probe was absent, one conditional PUT returned 200, GET 200 matched all 40 bytes within 8.563 MiB.
- 2026-12-12T22:00:33+00:00 `rotate-probe-delete` `pending` — Verify the single synthetic key content and delete only that key using the new parent, then verify absence. One further probe attempt remains reserved for cleanup only.
- 2026-12-12T22:01:04+00:00 `rotate-probe-delete` `outcome` — Parent GET 200 matched the 40 byte probe and the only DELETE returned 204. Independent GET returned 404 NoSuchKey. Child state removed. Prior 8.563 MiB bucket and 8.722 MiB archive reservations retained.
- 2026-12-12T22:01:10+00:00 `rotate-stage-secret` `pending` — Stage only the new S3 secret on a nonserving Broker version with the proven module bytes, verify its binding and remove the local secret.
- 2026-12-12T22:01:42+00:00 `rotate-stage-secret` `outcome` — Verified new parent secret in a non serving Broker version and removed the local staging file.
- 2026-12-12T22:01:47+00:00 `rotate-stage-deployer` `pending` — Reserve one staged Deployer version with unchanged code and the rotated Broker profile.
- 2026-12-12T22:02:07+00:00 `rotate-stage-deployer` `outcome` — Verified unchanged Deployer code and rotated profile in a non serving version.
- 2026-12-12T22:02:13+00:00 `rotate-select-deployer` `pending` — Reserve selection of the verified Deployer version with the rotated profile.
- 2026-12-12T22:02:36+00:00 `rotate-select-deployer` `outcome` — Verified selection of the reviewed Deployer code and replacement Broker profile.
- 2026-12-12T22:02:41+00:00 `rotate-set-fingerprint` `pending` — Reserve updating the existing repository profile fingerprint after Deployer selection.
- 2026-12-12T22:02:57+00:00 `rotate-set-fingerprint` `outcome` — Verified the repository fingerprint matches the rotated Deployer profile.
- 2026-12-12T22:03:03+00:00 `rotate-protected` `pending` — Reserve one protected Broker dispatch and approval with the permitted provider upload and activation starts.
- 2026-12-12T22:06:02+00:00 `rotate-protected` `outcome` — Verified protected Broker deployment receipt and selected Broker and Deployer code and bindings. Both primary routes remain enabled and previews remain disabled.
- 2026-12-12T22:06:17+00:00 `rotate-retire` `pending` — Deployment run 49031964206 passed on attempt one. Profile, binding, no expiry policy and unchanged module verified. Anonymous exchange returned 401 and public DEB SHA256 matched. Revoke only the disabled expiring parent.
- 2026-12-12T22:06:49+00:00 `rotate-retire` `outcome` — Confirmed old parent removed from inventory and old ID read returned 404. New parent active with no expiration and same dedicated role. Public DEB and 401 negative control unchanged. Temporary secret and child removed. Totals 109/120 configuration and 17/18 probes, 4.90 USD reserved. Retain at most 2 KiB of private identity metadata within the prior 8.722 MiB allowance. No new APT dispatch.
