# Workflow Delivery v3 Requirements

## Status

This page defines the required behavior and scope of the repository-internal
Workflow Delivery application. The [HLD](high-level-design.md),
[middle-level design](middle-level-design.md) and
[integration contracts](middle-level-design.md#integration-mapping) realize it; the
[application README](../README.md) owns the implemented interface. The
[record policy](../../../../../docs/governance/record-system.md#work-authorization-and-concurrency)
and [Delivery Wave](../../../../../docs/delivery-wave.md) govern work
authorization, and the [handoff](agent-handoff.md) routes operating entry points
and retained limits. Historical records and evidence keep their original scope
under the [historical source rule](README.md#historical-source-rule).

Substantive product or scope changes require explicit owner confirmation;
records and implementation evolve concurrently under
[the record policy](../../../../../docs/governance/record-system.md#work-authorization-and-concurrency),
staying self-consistent at merge before callers switch. A feasibility conflict
returns to an explicit requirement decision. Prior success does not qualify a
different implementation or environment.

## Mission

Workflow Delivery validates changes and delivers software from this polyglot
monorepo using GitHub Actions and native ecosystem tools.

It supports five journeys:

1. Validate an exact change candidate using meaningful impact selection, or
   perform an explicitly requested full validation.
2. Exercise release preparation and qualification from a selected development
   revision without publication capability.
3. Publish a qualified release unit to Buddy from an allowed repository ref.
4. Publish a qualified release unit to Official from an eligible official ref.
5. Report existing, partial, conflicting or uncertain destination state and
   support bounded ordinary recovery where the destination contract permits it.

CI determines whether a candidate satisfies its applicable quality requirements.
Release independently builds and qualifies the complete requested output set,
then determines whether the selected destination satisfies the release request.
The system explains scope, results and external effects sufficiently for an
operator to act on them.

When qualities conflict, prioritize security and correctness, then traceability
and explainability, then evolvability and recoverability, then latency and cost.

## Design Assumptions

Rely on documented Git, GitHub Actions, identity-provider, ecosystem-tool and
registry contracts within their actual limits. The application owns its request
bindings, input selection and result checks. It does not reimplement platform
approval, scheduling or registry concurrency guarantees.

If a required lower-layer capability is unavailable, report the affected path
as unsupported. Application locks, reservations, ledgers or repeated probes
cannot establish a missing native guarantee. Finite observations can establish
integration evidence, not universal service behavior.

Native destination differences include identity normalization, file-level
versus package-level creation, duplicate responses, visibility delays, metadata,
credential scope and administrative deletion. An adapter must state the native
semantics on which its supported operations depend. Do not assume atomic
multi-file publication, global read consistency, permanent availability or
permanent coordinate reservation where the destination does not provide them.

An authorized writer of publication control code is inside the publisher trust
boundary. Environment approval does not independently validate that code.
Intended-package checks cannot narrow the actual package reach of a repository
token. Configuration review must acknowledge effective credential scope; the
application must not claim isolation beyond that scope.

## System Requirements

### System Scope and Separation

- **WD-SYS-001:** Provide CI and Release as distinct business capabilities with
  independent qualification and publication decisions. This does not require
  matching internal models, components, record hierarchies or job graphs.
- **WD-SYS-002:** CI and Release must use consistent native repository,
  dependency, version and build semantics for the same subject. Sharing their
  implementation is justified by actual common behavior, not required symmetry.
- **WD-SYS-004:** Native platform permissions, Environment protections and
  destination publisher configuration own publication authorization. A workflow
  must not grant itself authority or maintain a parallel dynamic admission
  authority, reviewer mirror or platform-approval proof system. A bypass allowed
  by effective native policy counts as native authorization.
- **WD-SYS-005:** Each decision or external action must identify its immutable
  source target and complete intended scope. The application must preserve the
  binding between request, qualified outputs and destination across actual
  execution and permission boundaries.
- **WD-SYS-006:** Missing or conflicting facts required to establish scope,
  eligibility, qualification or completion must produce an explicit failure or
  unknown result; they must not be interpreted as success or non-applicability.

### CI Qualification

- **WD-CI-001:** Identify the exact candidate tree and the comparison basis
  appropriate to the event, including PR merge, merge-group and push inputs.
- **WD-CI-002:** For supported repository structures, derive affected projects
  and release units from changed paths, native dependency facts, shared inputs
  and explicit relationships unavailable from native tools. Include required
  transitive consumers and exclude work known to be unrelated. The system need
  not prove a mathematically minimal scope or model arbitrary build systems.
- **WD-CI-003:** Establish the complete required check and artifact scope before
  execution. Genuine global inputs and documented native workspace or aggregate
  operation boundaries may broaden scope, with the reason visible. Unknown
  ownership, failed native evaluation, missing dependency facts or an unsupported
  relevant structure must fail planning. Automatic full execution must not hide
  analysis failure or be reported as successful impact selection.
- **WD-CI-004:** Build every publishable artifact variant of each affected
  release unit. Selection narrows the affected units, not their required
  variant coverage.
- **WD-CI-005:** Run all required checks selected by each project's effective
  quality requirements and distinguish them from advisory checks. Executors
  must not silently remove, substitute or downgrade required work.
- **WD-CI-006:** CI succeeds only when every required result is present and
  satisfied for the selected candidate and scope. Missing, skipped, cancelled,
  timed-out, unknown or conflicting required outcomes cannot become success.
- **WD-CI-007:** Report an explainable candidate-bound result through the
  applicable GitHub check. Preserve enough information to reconstruct the scope
  and required outcomes; no additional internal verdict database is mandated.
- **WD-CI-008:** CI must have no publication capability and must not authorize
  Release.
- **WD-CI-010:** HK owns source and configuration conformance; CI owns project
  unit, scenario and integration checks. The workflow control package is tested
  when its implementation, tests, consumed definitions or actual dependencies
  select it, with one owner in ordinary CI. Unrelated changes must not select
  it. Local and explicit complete validation remain available. A control-package
  test result is not another project's qualification or Release qualification.
  Smoke dependencies have no special publication-admission rule.
- **WD-CI-011:** Provide an explicit full-validation mode separately from
  incremental selection. A result must state the scope actually covered; a
  supported-subset validation must not claim repository-wide completeness.
- **WD-CI-012:** Provide shared quality infrastructure and ecosystem presets
  while allowing project-specific choices and gradual adoption. Strengthening
  required policy semantics must be identifiable and explicitly adopted by
  affected projects; equivalent implementation repairs need not create a new
  policy version. Projects need not all use the same baseline. Required checks
  under the selected baseline remain mandatory. This does not require a general
  policy language, migration service or indefinite support for old presets.
- **WD-CI-013:** A project may adopt repository-locked checks of a finite
  model, a deterministic implementation decision against model-generated
  outcomes, or external implementation observations against a model. Select
  each adopted check on changes to its model, referenced inputs and tools.
  Also select implementation comparisons and replays on changes to their
  implementation, native dependencies, shared build inputs or verification
  driver. Report the actual bounded result for each required check on the
  tested candidate. Incomplete evidence cannot satisfy a required comparison
  or replay. A project can also adopt solver proofs by committing a suite
  under the repository proof convention. Discover each suite independently
  of the product language, select its declared obligations on changes to
  proof inputs or the locked proof toolchain, and require every named
  outcome on the candidate.

### Release Delivery

- **WD-REL-001:** A request identifies one release unit, an immutable full Git
  commit, a channel and one selected destination. Identify its canonical NBGV
  version, native package coordinate and complete intended output set. Distinguish
  the product/version from a particular execution and its external effects;
  this does not require a global product-to-commit index. The sole exception
  is `nbgv-python`: it supplies NBGV to Python builds and must not version
  itself through itself, so its committed static native version takes the
  place of the canonical NBGV version in both channels
  ([WD-CHN-002](#buddy-and-official-channels)).
- **WD-REL-002:** Enforce the selected channel's ref eligibility and the actual
  destination authorization before a live side effect. Source and configuration
  declarations must not substitute for native permission enforcement.
- **WD-REL-003:** Select live publication or dry run explicitly. Bind planning,
  build and qualification to the selected revision and the relevant build,
  dependency and version inputs. Missing history or native facts needed for a
  correct NBGV result block planning. Internal snapshot counts, record order and
  serialization boundaries are design choices.
- **WD-REL-004:** Release builds and qualifies its own complete output set.
  WD-OPS-010 permits a portable recovery dispatch to reuse a previously
  qualified Release set. CI
  artifacts, checks and verdicts do not substitute for Release qualification;
  cross-run CI artifact promotion is outside the initial scope.
- **WD-REL-005:** CI and Release must use equivalent build definitions for the
  same variant and inputs. Build, package metadata and publication must agree
  with the selected native NBGV projection, or the committed static version for
  the WD-REL-001 exception. Do not invent versions, use fallback
  fields or append execution-derived suffixes to work around invalid input.
- **WD-REL-006:** Ordinary rebuild-based recovery requires identical original
  package bytes for the same target, relevant frozen inputs and supported
  toolchain. Routine releases need not duplicate-build to certify this. Do not
  require equal package bytes across different commits: native source metadata
  may change even when the product version and project content do not. Unrelated
  changes must not force republishing unchanged products. Genuine shared build
  and dependency inputs belong in version and impact declarations.
- **WD-REL-007:** Before a publication authorization gate, expose the exact
  target, destination, package/version, complete artifact set and intended
  operations for review when native policy requires review. Preserve the binding
  from that request to the actual publication. Rely on the native gate; do not
  mirror reviewers, replay approval/deployment history or create an additional
  application authorization certificate merely to prove it passed. An already
  satisfied request needs no write capability or write-approval ceremony.
- **WD-REL-008:** Only the authorized publisher may acquire the destination's
  supported short-lived write capability. Build and qualification have none.
  Observation uses public access or the minimum required read-only authority.
  Authorization failure must not trigger a long-lived-credential fallback. The
  sole exception is Firefox Add-ons (AMO) and Microsoft Edge Add-ons, which offer
  no short-lived write capability: their publisher uses long-lived API
  credentials held only as secrets of the store's Release Environment and
  available only to the publish job. The Chrome Web Store publisher obtains a
  short-lived token through Google Cloud Workload Identity Federation; its live
  observation uses a separate read-only token of that identity with only the
  `chromewebstore.readonly` scope. AMO reads require the write credentials,
  so only its publish job observes the version before and after submission.
  Edge has no listing/version read endpoint: its first submission may proceed
  with an `Unobserved` prestate as the sole exception to the pre-mutation
  observation rules in WD-OPS-001 and WD-OPS-002. This does not establish absence
  or exact state. Its publisher polls the upload and submission operations;
  completion still requires WD-REL-009. After an unknown outcome, a fresh live
  Edge request requires the owner to check Partner Center and establish that
  the version was not received; no automatic retry or resubmission is allowed.
  Both publishers emit credential-free, request-bound observations for result
  evaluation. A live AMO or Edge request therefore
  always passes the native gate, even when already satisfied
  ([WD-REL-007](#release-delivery)). Because the Chrome identity is
  write-capable, a browser-store dry run acquires no store credential, including
  the Chrome read-only token, and reports the store state as unobserved. When an
  Official package or browser-store unit also completes a GitHub Release anchor
  under WD-RET-004, `contents: write` on the repository `GITHUB_TOKEN` is
  held only by the dedicated post-destination anchor completion job; `prepare`
  and `observe` retain read-only repository permissions.
- **WD-REL-009:** Keep upload-command results and business request completion
  distinct. Record success, failure or ambiguity of the actual command accurately.
  While an execution remains active, bounded authoritative verification may
  establish completion despite a lost or unsuccessful upload response, but only
  if the complete intended state and all required qualification, artifact and
  destination conditions are established. Post-publication completion is the
  authoritative registry or platform observation of each exact intended
  coordinate together with downloaded served bytes equal to the qualified
  originals; for GitHub Releases these are the downloaded release assets. For
  adopted Official package and browser-store units under WD-RET-004, Official
  completion requires both the primary destination's completion condition and
  byte-equal observation of the `release/<unit>/v<version>` GitHub Release
  anchor and its prepared assets at the selected commit. The
  Chrome Web Store, AMO and Edge Add-ons re-sign or repack submissions and do
  not serve them during review; for these three destinations completion is
  instead the store API reporting the submitted version as received, in review
  or published. nuget.org repository-signs every accepted package, so the
  served bytes never equal the original, and its package versions are
  immutable; for nuget.org completion is instead the nuget.org API reporting
  the exact package ID and normalized version as available, observed within a
  bounded indexing wait. A version already available before the upload
  satisfies the primary destination by observation, without content proof.
  Official request completion also requires its GitHub Release anchor under
  WD-RET-004. Outside the stated exceptions, version-label equality or a
  successful command alone is insufficient.
  Completion by observed state must not claim that this invocation created the
  remote objects.
- **WD-REL-009A:** Report whether the request is satisfied, whether mutation was
  attempted, the command outcome and any unresolved effects. Do not convert a
  terminal failure into success retrospectively or invent missing publication
  evidence from a platform job's success. Missing final records after publication
  may leave effects unknown. Platform results remain authoritative for native
  execution facts; application checks establish business completion.
- **WD-REL-010:** Recovery must not depend on exhaustive discovery of prior
  Actions runs, artifacts or an application-maintained release history. Use the
  current request, the business data required across its real boundaries and
  authoritative destination observation.
- **WD-REL-012:** Qualify both artifact contents and clean native consumption of
  the complete release set. A project-reference substitute, populated consumer
  cache or source checkout must not hide missing package contents or undeclared
  consumer prerequisites. Concrete checks and supported runners follow the
  project's selected quality contract and ecosystem semantics. Release
  preparation satisfies this requirement by clean local consumption of the
  qualified originals before publication. Post-publication completion does not
  repeat native consumption; byte equality with those originals carries the
  qualification to the published state. For the three browser-extension stores
  of the WD-REL-009 exception, qualification covers the submitted originals and
  makes no claim about the store-processed package. For nuget.org,
  qualification covers the uploaded originals and makes no claim about the
  repository-signed package.

### Buddy and Official Channels

- **WD-CHN-001:** Buddy provides distributable previews using destination,
  coordinate and capability policy distinct from Official. It permits real
  publication from allowed development branches; this is ordinary channel
  behavior and is not a smoke-only exception. Channel isolation need not change
  the canonical product-version string and must reflect actual token reach.
  GitHub Releases publish Buddy as a prerelease and Official as a release. The
  browser-extension stores (Chrome Web Store, AMO and Edge Add-ons) are Official
  destinations only; their Buddy request is a dry run.
- **WD-CHN-002:** Official publication uses the canonical NBGV version and its
  correct native projection, or the WD-REL-001 static version, from an eligible,
  reviewed official ref. The
  [current Official scope](integration/common.md#official-channel-scope) states
  the implemented set. NBGV can give different repository commits the
  same public product version when relevant version inputs are unchanged. A
  version label alone does not identify exact package bytes or prove two release
  requests equivalent.
- **WD-CHN-003:** Buddy outputs and results must not be reclassified or promoted
  as Official qualification or publication.
- **WD-CHN-004:** Dry run must exercise the selected revision's release code,
  build and qualification, including from development branches. It must acquire
  no publication capability, perform no destination mutation and make no live
  completion claim. Report hypothetical operations and the boundary it actually
  exercised. Do not require live ref eligibility merely to test release code.

### Governed Control Code

- **WD-AUTH-001:** CI control comes from the candidate revision; Release control
  and product source come from the selected release revision. Official uses
  eligible reviewed official refs. Buddy uses its allowed refs. Dry run uses the
  selected simulation revision. WD-OPS-010 uses current main control and binds
  the product revision from the verified original preparation.
- **WD-AUTH-002:** Control-code and configuration changes follow the repository's
  applicable review rules and the channel's native platform protections. These
  controls belong to those authorities, not a duplicate V3 runtime policy file.
- **WD-AUTH-003:** A reviewed control-code change becomes usable as part of the
  resulting revision without an independent application promotion protocol.
  Changes elsewhere in Git history must not invalidate a running request merely
  because a former Governance path was touched or restored. Revocation and
  cancellation use native platform controls within their actual limits.

### Trust and Capability Isolation

- **WD-SEC-001:** Execution of project, build or package-defined code must not
  share publication credentials or a mutable execution context with privileged
  publication control. Native metadata evaluation that executes project code
  belongs in the unprivileged context.
- **WD-SEC-002:** Scope and result decisions consume the required native facts
  and outputs without allowing project-code execution to alter trusted control.
  An ordinary internal function boundary alone does not require a new security
  proof, persistent record or independent job.
- **WD-SEC-003:** The publisher uses the selected control revision and verified
  qualified artifacts. It must not run product build code, gemspec evaluation or
  package lifecycle scripts with publication capability. Bind the actual request
  to package, version, destination and outputs; trust in the platform does not
  establish bindings that application code itself selects.
- **WD-SEC-004:** Use the narrowest supported credential scope and acknowledge
  broader platform grants. Provisioning and configuration changes must establish
  the intended Environment and publisher settings. Do not continually duplicate
  those settings in dynamic admission files or claim that an application check
  makes a broad credential package-specific.

### Observation, Retry, and Recovery

- **WD-OPS-001:** Observe the selected destination before mutation and compare
  its native coordinates and actual required artifact state with the qualified
  set. The adapter reports absent, exact, partial, conflicting or unknown state
  where applicable, subject to the Edge first-submission exception in
  WD-REL-008. Routing labels are not source or artifact identity.
- **WD-OPS-002:** Exact complete state can satisfy a request without a write.
  Absent state can permit native creation. Conflicting or unknown required state
  blocks mutation, except for Edge's `Unobserved` prestate under WD-REL-008.
  A supported, explicitly verified exact subset can permit
  missing-file completion in a fresh request; this is not a general promise to
  repair partial releases. Never implement publication by active-version
  overwrite, delete-and-recreate or application-driven blind mutation retries.
  Invoke the supported native publisher once for each still-needed file or
  native operation. Its built-in, bounded transport retries are part of that
  invocation and may resend a request after an internally ambiguous response;
  they are delegated native behavior, not additional application attempts.
  After the invocation reports failure or ambiguity, or is interrupted, stop
  further application mutation; bounded read-only verification may still
  establish completion under WD-REL-009. Do not restart the publisher
  automatically or claim that one invocation guarantees one network write.
  Incomplete or uncertain sets remain incomplete or unknown.
- **WD-OPS-003:** Ordinary live recovery starts a new manual dispatch. GitHub job
  reruns are not a supported live recovery mechanism.
- **WD-OPS-004:** A rebuild-based recovery dispatch uses the release's
  original source/control revision and relevant inputs, rebuilds and qualifies
  its own complete set, reobserves the destination and obtains current native
  authorization when a write remains. It must not reuse prior approval or
  silently substitute older artifacts. A same-version rebuild from another
  commit is not proof of exact recovery; mismatched bytes block publication.
  Edge cannot reobserve its version; a fresh request after an unknown outcome
  instead requires the owner check defined in WD-REL-008.
- **WD-OPS-005:** A control-code fix produces a new revision. Ordinary recovery
  does not combine repaired latest tooling with an older target. A defect may
  require a new product version or a separately decided exceptional operation;
  no universal repair or resume engine is required.
- **WD-OPS-006:** Each request targets one destination. Native multi-file upload
  may expose partial state. No cross-registry transaction, rollback, compensation
  or full-set atomicity is promised beyond native capabilities.
- **WD-OPS-007:** State that cannot safely continue through supported observation
  and a fresh dispatch requires a separate operator decision. Normal publication
  must not delete, restore, retarget or change access as automatic repair.
- **WD-OPS-008:** Exceptional administrative corrections use separately
  authorized platform operations and retain the relevant incident and
  before/after information without rewriting release history. A generic
  remediation subsystem is outside the product scope.
- **WD-OPS-009:** Preserve appropriate source information through the ecosystem's
  native package metadata and applicable platform provenance mechanisms. Keep
  the source-to-artifact-to-destination binding needed by the request. Do not
  require V3-specific in-package JSON, source-code inclusion, an identical commit
  field across ecosystems, or a universal attestation service. Native metadata
  availability and assurance differ and must be stated by the adapter; none
  substitutes for checking the actual required artifact state.
- **WD-OPS-010:** A live portable NativeAOT GitHub Release recovery may use one
  intact qualified preparation from a completed prior live Release attempt.
  A fresh main dispatch identifies the source run and immutable artifact.
  Current control verifies the source and the full original set, observes the
  existing tag, digest-bound Release body and served assets, and obtains current
  authorization for missing uploads. A missing or conflicting Release blocks
  writes, including after the gate. CI preparations and individual producer
  artifacts cannot be used as recovery sources.

### Evidence, Decisions, and Explanation

- **WD-EVD-001:** At an actual transfer or trust boundary, validate the target,
  purpose, scope, producer and artifact integrity needed by the consumer. Use
  native transport guarantees where they suffice; do not reconstruct their own
  proof chain. Internal trusted calls need no serialize-and-readmit ceremony.
- **WD-EVD-002:** Preserve terminal results and uncertainty. A later observation
  or new request can add information but must not erase or relabel earlier
  failures. This does not require a permanent append-only application ledger.
- **WD-EVD-003:** CI explanation connects relevant changes and dependency reasons
  to selected projects, variants, required checks and outcomes, including the
  reason for any legitimate broad selection or planning failure.
- **WD-EVD-004:** Release explanation connects target, version, channel, artifact
  set, destination, authorization boundary, observed state, attempted effects,
  command results and business completion, with the next supported operator action.
- **WD-EVD-005:** Persist business data when it must cross a permission or process
  boundary or survive interruption and recovery. In particular, interrupted
  publication must not be mistaken for proven absence of effects. Record formats
  and write placement follow those concrete consumers; every conceptual stage
  does not need a durable record. Optional telemetry failure does not change an
  otherwise established business result.
- **WD-EVD-006:** Artifact transfers must identify the intended immutable output
  and enforce the relevant provenance and integrity bindings. A mutable display
  name or an unqualified latest-artifact lookup is insufficient. Rely on native
  immutable artifact identity and integrity facilities where applicable.

### Retention and Platform State

- **WD-RET-001:** Caches are performance mechanisms, not evidence of successful
  qualification or authoritative release state.
- **WD-RET-002:** Retain the artifacts and business information required across
  approval waits and the supported recovery period within actual platform
  retention limits. Expiry cannot be ignored or treated as permission to invent
  missing facts. Concrete durations belong in the supported operation design.
- **WD-RET-003:** Longer-lived source and publication information may use native
  package metadata, tags, destination records and platform releases or
  attestations where appropriate. No uniform capability is assumed.
- **WD-RET-004:** No permanent external release ledger or global
  product-to-target binding index is required. A GitHub Release that is a unit's
  selected destination is ordinary publication. For adopted Official package and
  browser-store units (`NuGet`, `Python`, `npm`, `Ruby` and `BrowserStore`),
  Official completion creates and verifies the `release/<unit>/v<version>` Git
  tag at the selected commit and its corresponding GitHub Release page,
  populated with the bounded 1–2 version `CHANGELOG.md` release body and the
  request's prepared original files, only after primary destination upload or
  submission is acknowledged or observed satisfied. NuGet requires positive
  availability observation before the GitHub write and opts out of GitHub Latest
  on creation. Other anchors use GitHub's default latest-release selection.
  Buddy package and browser-store runs create neither tag nor GitHub Release.
- **WD-RET-005:** If required state cannot be established after record expiry,
  report that limitation and block the affected operation. Native current-state
  observation may suffice where its contract allows it; absent active state
  does not prove a coordinate never existed or authorize restoration.

### Concurrency

- **WD-CON-001:** CI may cancel work superseded by a newer candidate.
- **WD-CON-002:** Select semantic work and real prerequisites in V3; delegate
  job execution, waiting and concurrency to GitHub Actions and native tools.
  Serialize this repository's publication work by destination registry and
  package using supported native concurrency. Do not require general resource
  sets, overlap locks or arbitrary dynamic task-graph execution.
- **WD-CON-003:** Do not automatically cancel an in-progress live publication
  when another request arrives. Explicit platform cancellation can still leave
  uncertain external effects and requires ordinary recovery handling.
- **WD-CON-004:** External writers are coordinated by the destination's native
  guarantees. V3 must handle their observable results but cannot claim a global
  lock, ordering guarantee or transaction across platforms.
- **WD-CON-006:** Duplicate pending requests may be rejected or coalesced using
  native workflow semantics, without an unbounded application queue. Do not
  promise FIFO execution, fairness or lossless enqueueing beyond the platform.

## Quality Attributes

- **WD-NFR-001:** Security and correctness take precedence within the stated
  platform and accepted-writer trust boundary. Scope claims must not overstate
  the protection supplied by application checks or native credentials.
- **WD-NFR-002:** An operator must be able to understand scope, checks,
  authorization, actions, outcomes and uncertainty from the ordinary result.
- **WD-NFR-003:** New ecosystems, destinations or special projects may require
  explicit adapter implementations. Use common business contracts where behavior
  is shared without requiring all native capabilities to be symmetric.
- **WD-NFR-004:** Bounded recovery must preserve request identity and truthful
  external-effect information without depending on exhaustive platform history.
- **WD-NFR-005:** Ordinary PR CI has a P95 12-minute result objective. Genuine
  broad control, policy, toolchain and multi-unit changes are measured separately.
  Evaluate selectivity as well as latency; a fast blanket run is not evidence
  that incremental selection works.
- **WD-NFR-006:** Performance work must not weaken required checks, variant
  coverage, application binding checks or native authorization.
- **WD-NFR-007:** Validation should protect user journeys, impact correctness,
  actual boundary contracts and effect/recovery behavior. It must not fix the
  exact internal record count, component layout or job graph, or attempt to
  re-prove guarantees already owned by a supported platform.

## Non-Goals

The initial product does not replace native build tools; implement a general
workflow scheduler or quality-policy language; maintain dynamic Governance
admission files or a second approval system; provide cross-platform locks,
transactions or a permanent release ledger; prove arbitrary artifact equivalence
across commits; promote CI artifacts into Release; resume nondeterministic
publication from historical sealed artifacts; or automate general registry
administration and repair.

Smoke projects exercise these ordinary contracts. Their names, marker APIs,
initial support matrices, proving order, finite operation budgets and spent
authorizations belong to project descriptions, adapter/support designs and
operation or evidence records. They confer no special publication trust.

## Retired Requirement Identifiers

These nonnormative markers keep established identifiers and the section anchors
cited by retained evidence. The named authority owns any retained behavior. The
[pre-contraction requirements][pre-contraction-requirements] hold the original
text for historical readers. A slice was one closed campaign's per-ecosystem
delivery increment, such as the npm first slice or the NuGet second slice;
`WD-SLICE-*` and the slice headings below keep their identifiers.

- **WD-SYS-003:** Retired - current authority: WD-SYS-001
- **WD-CI-009:** Retired - current authority: WD-CI-011
- **WD-REL-007A:** Retired - current authority: WD-REL-009A
- **WD-REL-011:** Retired - current authority: WD-SYS-004
- **WD-CHN-005:** Retired - current authority: WD-CHN-001
- **WD-AUTH-004:** Retired - current authority: WD-REL-008
- **WD-AUTH-005:** Retired - current authority: WD-SYS-004
- **WD-AUTH-006:** Retired - current authority: WD-SYS-004
- **WD-SEC-005:** Retired - current authority: WD-REL-008
- **WD-OPS-002A:** Retired - current authority: WD-OPS-002
- **WD-CON-005:** Retired - current authority: WD-OPS-008
- **WD-SLICE-001:** Retired - current authority: WD-AUTH-001
- **WD-SLICE-002:** Retired - current authority: WD-REL-007
- **WD-SLICE-003:** Retired - current authority: WD-REL-008
- **WD-SLICE-004:** Retired - current authority: WD-SEC-004
- **WD-SLICE-005:** Retired - current authority: WD-SEC-004
- **WD-SLICE-006:** Retired - current authority: WD-OPS-007
- **WD-SLICE-007:** Retired - current authority: WD-SYS-004
- **WD-SLICE-008:** Retired - current authority: WD-SYS-004
- **WD-SLICE-009:** Retired - current authority: WD-REL-012
- **WD-SLICE-010:** Retired - current authority: WD-OPS-003
- **WD-SLICE-011:** Retired - current authority: WD-SYS-004
- **WD-SLICE-012:** Retired - current authority: WD-OPS-003

### NuGet Second Slice

- **WD-NUGET-001:** Retired - current authority: WD-REL-001
- **WD-NUGET-002:** Retired - current authority: WD-REL-005
- **WD-NUGET-003:** Retired - current authority: WD-SEC-001
- **WD-NUGET-004:** Retired - current authority: WD-SEC-004
- **WD-NUGET-005:** Retired - current authority: WD-REL-012
- **WD-NUGET-006:** Retired - current authority: WD-OPS-002
- **WD-NUGET-007:** Retired - current authority: WD-REL-009
- **WD-NUGET-008:** Retired - current authority: WD-SYS-004

### Python Smoke Slice

- **WD-PY-001:** Retired - current authority: WD-REL-001
- **WD-PY-002:** Retired - current authority: WD-REL-005
- **WD-PY-003:** Retired - current authority: WD-REL-012
- **WD-PY-004:** Retired - current authority: WD-REL-004
- **WD-PY-005:** Retired - current authority: WD-OPS-002
- **WD-PY-006:** Retired - current authority: WD-OPS-002
- **WD-PY-007:** Retired - current authority: WD-SYS-004
- **WD-PY-008:** Retired - current authority: WD-SYS-004
- **WD-PY-009:** Retired - current authority: WD-SEC-004

### Ruby Smoke Slice

- **WD-RUBY-001:** Retired - current authority: WD-REL-001
- **WD-RUBY-002:** Retired - current authority: WD-REL-005
- **WD-RUBY-003:** Retired - current authority: WD-REL-006
- **WD-RUBY-004:** Retired - current authority: WD-REL-009
- **WD-RUBY-005:** Retired - current authority: WD-OPS-002
- **WD-RUBY-006:** Retired - current authority: WD-SYS-004
- **WD-RUBY-007:** Retired - current authority: WD-SEC-004

[pre-contraction-requirements]: https://github.com/hcoona/three/blob/f1c3ec1039625464d76cf09a06bd2363fdaaf056/src/public/lib/three-workflow-delivery-v3/docs/requirements.md

## Requirement Change Review

Requirements review is complete when the supported journeys, mandatory behavior,
non-goals and platform assumptions have explicit dispositions and no unresolved
product decision is hidden in implementation detail. Architecture reconciliation
maps the confirmed behavior to responsibilities and necessary contracts.

Later design cannot silently weaken these requirements. Support and completion
claims require the corresponding implementation and validation; requirements
acceptance alone supplies neither. The [repository record policy](../../../../../docs/governance/record-system.md#work-authorization-and-concurrency)
owns work authorization, including positive
[Delivery Wave](../../../../../docs/delivery-wave.md) grants and their closure.
