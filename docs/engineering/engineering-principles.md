# Shared Engineering Principles

The repository owner maintains these principles for authors and reviewers of
design, security and validation decisions. Apply the relevant sections with the
owning project's accepted requirements and concern records. Project scope, threat
models, validation gates and [work authorization](../delivery-wave.md) retain
their existing authorities. Concrete decisions belong in the owning project or
its work carrier; this shared guide does not combine project knowledge.

## Design

### Default Workflow for Behavior Changes

Start from the behavior, even when the change starts in code. Formal
specification and verification are the default, not a sequence of assurance
levels. A formatting or wording correction with no behavioral effect needs no
new model.

1. **Recover intent.** Start with the owning requirement or README on `main`,
   or the owner's stated goal for new behavior. When an inherited constraint
   drives the design, challenge it before proposing scope: who would lose
   what if we narrowed or removed it? Compare that loss and the cost of
   migration with the ongoing cost of support. Distinguish what users need
   during migration from what they need afterward. Flag proposed changes
   to accepted commitments for the owner. Identify constraints,
   assumptions, permitted outcomes and a concrete forbidden outcome. Keep
   design alternatives and their tradeoffs distinct from accepted behavior.
2. **Specify and check the property.** Write or reuse a small specification:
   for example, an input/output relation, an invariant over transitions or a
   refinement mapping. Choose the [method](#formal-modeling-and-implementation-alignment)
   by property. Challenge it with the forbidden outcome before relying on it.

    Ask for missing goals, facts or authorization as soon as needed. **Before
    asking the owner to choose a contract, API or design, or implementing
    that choice**, use a current result to show what an observer would see
    in a case that distinguishes the alternatives, what the check rules out
    and what remains open. Missing, stale or unrelated evidence is a gap,
    not a counterexample. If a formal check is impractical, explain the gap,
    substitute evidence and remaining uncertainty at this point; this does
    not waive an existing obligation.

3. **Refine the design.** Follow the distinguishing case from the checked
   property to the [implementation contract](#refinement-and-implementation-contracts).
   For a change that starts in code, follow the same path in reverse: which
   assumption or effect changes, and which commitment depends on it?
4. **Implement and compare.** Compare the new or replacement implementation's
   observable results or traces with the specification. Revisit affected
   checks when assumptions or behavior change. Exploring current behavior
   does not validate a replacement.
5. **Review two things separately.** One PR may change both the implementation
   and the standard. Separate the candidate's results and limits from proposed
   changes to commitments or verification obligations. Adding a regression
   case can satisfy an existing obligation without changing it. Show the old
   and proposed guarantees, including what a removed check could catch.
   Compare against accepted `main` independently of candidate-controlled
   checks. When a mapping or filter changes, [trace the same edit](../../src/private/app/engineering-harness/README.md#compare-behavior-and-checks-optional)
   in both versions. Running a check by name can hide the fact that the
   usual workflow no longer lists it or runs it for that edit.
   Changes to the standard need
   [independent review](../governance/record-system.md#independent-review-applicability)
   and explicit owner disposition. Passing checks cannot approve such a change.

Feed a failure back to the owning requirement, model, design, observer or
implementation according to its cause. Preserve a distinguishing case where
it can prevent recurrence. Use existing project records for durable decisions
and the PR for run results; this workflow requires neither a new record family
nor a new CI gate. The [engineering harness](../../src/private/app/engineering-harness/README.md)
provides local entry points for selected journeys.

### Refinement and Implementation Contracts

What would a replacement have to preserve? For a simple transformation, the
checked input/output relation may suffice. When a behavior spans components
or steps, identify who owns each effect, what that component can assume of
its dependencies and what it must guarantee in return. Explain how those
guarantees together satisfy the property. Map concrete states and events
back to the specification: which event establishes the result, which steps
leave it unchanged, and what can a caller observe if work stops partway?

For a replacement, trace how callers reach the model's initial state. An
[Options subscriber](../../src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/README.md#before-the-first-reload)
may fail to bind or recompile. Even if both succeed, registration can
sample the wrong value. If callers are meant to work unchanged, exercise
that path separately from any migration.

Ask both what a check might miss and what it might wrongly rule out:

- **Which differences belong in the specification?** The
  [candidate Options model](../../src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/NotificationHistory.tla)
  tracks values at admission and callback entry order. Neither says what a
  caller reads later through a retained mutable argument. A guarantee about
  that later read is a separate contract question.
- **Can the observations distinguish the outcomes?** In
  [LiteAgensh integration](../../src/private/app/lite-agensh/docs/architecture.md#two-phase-git-integration-and-protecteddiff),
  SQLite can say `committing` on either side of the Git ref update. Recovery
  checks target ancestry without repeating the update. In the
  [two crash scenarios](../../src/private/app/lite-agensh/docs/verification.md#workspace-trace-replay),
  the proposal head is either absent from the target history or is the tip.
  A merge that puts the head below the tip distinguishes ancestry from
  equality.
- **Would the check reject a permitted variation?** Where the contract
  leaves a choice open, try an allowed execution that differs from the
  baseline. In the [paired Options comparison](../../src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/README.md#two-subscribers-to-the-same-name),
  both listeners should see the change, but either can go first. Counting
  calls misses misdelivery; requiring the old order rejects a valid alternative.
  Keep ordering across components when the promise depends on it:
  [Notifier](../../src/public/app/coding-agent-notifier/docs/functional-requirements.md#fr-002-user-level-artifact-and-delivery-configuration-installation)
  must not replace its worker while a managed Local command still needs it.

### Explicit Assumptions and Dependency Responsibilities

Base each design on accepted requirements, concrete user scenarios and documented
dependency contracts. Identify assumptions that could invalidate a choice and
the boundary responsible for satisfying them. Rely on supported platform,
library and service abstractions within their declared contracts; application
code need not independently reimplement or mechanically prove those abstractions.

The application remains responsible for its request constraints and required
result checks. Trust in a dependency does not establish an undocumented
capability or prove that a particular configuration and environment satisfies
those constraints. When a required capability is absent, keep that path
unavailable. If the limitation blocks a required journey, report the feasibility
gap for owner disposition rather than silently weakening the requirement or
compensating through an expanded application boundary.

### Scenario-Driven Abstractions

Introduce a component, interface or extension point only when a current scenario,
responsibility boundary or independently changing dependency justifies it.
Evaluate the abstraction against the primary journey and another applicable
scenario or failure path; do not invent future consumers to justify generality.
A conceptual responsibility does not automatically require a separate service,
package, interface or class.

Keep design and implementation inside the accepted product boundary. Additional
consumer protocols, platform services or compatibility behavior require an
explicit owner scope decision and applicable accepted work authorization.

### Bounded Failure and Proportionate Assurance

When an edge case prevents establishing a required safety condition, use the
existing terminal outcome or mark the path unavailable. Do not add unbounded
retries, fallback chains or speculative repair mechanisms to make every
environment succeed. Apply accepted recovery and persistence semantics where
requirements already permit a safe outcome; fail-closed behavior does not turn
every recoverable condition into failure.

The project's security authority owns its threat assumptions and mitigation
tradeoffs; its validation authority owns the required scenario, unit, contract
and real-environment evidence. Mechanical checks and exhaustive testing do not
substitute for contextual design judgment.

### Architecture Views

Use standard C4 system-context and container views, with component views where
they clarify responsibilities inside a container. A C4 container denotes an
application or data store, not necessarily a deployment container. Use UML
sequence and state-machine views for interactions and lifecycles whose ordering
or termination matters. Keep each diagram at one stated level and consistent
with its surrounding authoritative text.

Choose diagrams for a concrete reader question; a complete diagram catalog is
not a deliverable. Existing user stories, requirements and validation scenarios
provide the requirements basis. Add a use-case diagram only if it resolves an
actual ambiguity about actors, goals or the system boundary.

## Security

Evaluate a mitigation against a concrete scenario, protected asset, credible
attacker or failure, and the trust boundary it crosses. Compare risk reduction
with implementation complexity, ongoing maintenance and operational cost.
Prefer the smallest mechanism that satisfies accepted security requirements;
speculative attack chains outside the project's stated threat model do not
justify unlimited application hardening.

Within that threat model, rely on documented protections of maintained
dependencies and platforms. Review the application's configuration and use of
those contracts rather than building a second implementation of their security
guarantees. Missing or contradictory capability evidence remains an integration
question, not a reason to assume a stronger guarantee.

If required trust or safety conditions cannot be established, fail closed at the
affected boundary using existing outcome semantics. Bound recovery and cleanup
to state the application owns and effects it is authorized to perform. Do not
broaden access, repair unrelated state or invent additional services to handle
an extreme case. Preserve explicitly permitted recovery and validated-success
outcomes with persistence warnings; those outcomes cannot bypass required
validation.

Cost is not permission to weaken an accepted requirement. If a required journey
cannot be realized under these assumptions at reasonable cost, present the
limitation and tradeoff for owner disposition. A broader threat model, reduced
security guarantee or expanded product boundary needs an explicit accepted
decision.

## Testing

Organize most business-behavior coverage around user journeys and applicable
interaction, reuse and failure scenarios. Exercise the application boundary with
controlled dependency substitutes where practical, and assert caller-visible
outcomes and required side effects. Scenario tests need not contact a service,
open real UI or run the entire deployed system.

Use focused unit tests for core algorithms and functions whose correctness
warrants precise protection, such as matching rules, invariant checks, outcome
classification and deadline transitions. Protect serialized public behavior with
contract tests. Avoid locking ordinary orchestration code to private method
calls, mock call counts, class layouts or incidental internal ordering. Required
ordering remains observable behavior to test. A behavior-preserving refactor
should not require rewriting business expectations.

Keep development-only fixtures and exploratory harnesses in local temporary
projects outside the repository; do not commit them. Design committed test
projects against the testing principles in this section and the owning project's
accepted behavior and contracts. Do not copy a development fixture directly into
the repository test suite as a substitute for that design.

Test layers and matrices describe coverage responsibilities, not a requirement
to repeat every case at every level. Choose the least costly level that
establishes the property. Rely on documented dependency contracts for delegated
behavior; test the application's use of the contract and integration assumptions
that could change an architectural choice. Do not attempt to re-prove a platform
or provider through an exhaustive mock suite.

Use public desk evidence when it answers a decision-relevant question. Support
claims depending on actual platform or external-system behavior still require
the applicable bounded observations; simulated success cannot supply that evidence. This
guidance does not waive primary-journey gates, required rechecks, experiment
authorization or accepted protocols. Evidence depth should reflect the decision,
credible failure and cost, rather than an arbitrary unit-test count or coverage
target.

### Formal Modeling and Implementation Alignment

Choose formal methods by the hazard they actually prevent rather than treating
deductive code proofs as a uniform ladder for every component. Reserve
code-level deductive verification and machine-arithmetic proofs for compact,
self-contained algorithms, memory invariants or numeric-overflow boundaries
where the verified body owns the risk. Use finite-state model checking for
protocols, concurrency, failure windows and cross-layer consistency; reserve
deductive model-level refinement proofs for durable core protocols whose change
rate and risk justify their ongoing proof-maintenance cost.

Bridge formal models to running implementations at observable boundaries rather
than reshaping production code around a proof or instrumentation tool:

- **Deterministic decisions and projections:** Prefer oracle conformance.
  Generate expected outcomes directly from the locked model checker and compare
  them against the real implementation in ordinary tests across C#, Python or
  JavaScript/TypeScript. Consider what the concrete inputs leave out. In the
  [Options comparison](../../src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/README.md),
  the same `A` to `B` transition can change just the endpoint or just the
  timeout. Comparing only endpoints can pass every history under the first
  mapping and miss every change under the second.
- **Stateful, cross-store, multi-process or asynchronous protocols:** Prefer
  non-invasive boundary trace validation. Capture actual committed state and
  external wire or process observations without production trace callbacks or
  custom source-instrumentation harnesses, then replay those finite traces
  against the unmodified formal model.

Do not extract trivial scalar wrappers, register database callbacks or maintain
bespoke source-to-model translators merely to push a thin slice of
orchestration code through a code-level prover while leaving governing
transaction boundaries, queries, lock order or recovery sequences unverified.
Prefer lightweight, language-agnostic verification built on the repository's
locked toolchains ([workspaces](workspaces.md#tla)) over single-language
instrumentation frameworks or unpinned pre-alpha orchestrators.

A passing model or happy-path trace does not establish general implementation
equivalence. Pair positive model and trace checks with deliberate semantic
negative controls that must be rejected, explicit incomplete-evidence
classification for truncated or missing observations, calibration of any
passive write or guard observer, and real code-mutation checks when introducing
or revising a validator to confirm it rejects a broken implementation. Keep
finite bounds, tested topologies, fairness assumptions and trusted adapters
explicit rather than collapsing distinct checks into one generic verified claim.

## Source

Adapted from the three engineering sections introduced by upstream PR #37 at
`hcoona/microsoft-authentication-cli@f2e36bbccbda134ed8aa21f783cd76a9cdbeaf64`:
[design principles][design-source], [security design tradeoffs][security-source]
and [test design and evidence selection][testing-source]. Monorepo adaptations
replace authentication-specific dependencies, scenarios and outcome examples
with each project's accepted counterparts; they do not import the source
product's scope, threat model or release gates. The
[default workflow](#default-workflow-for-behavior-changes),
[refinement guidance](#refinement-and-implementation-contracts) and
[formal modeling and implementation alignment](#formal-modeling-and-implementation-alignment)
subsections are repository-authored additions. The source
[copyright and MIT notice](../governance/reference-license.txt) is retained.

[design-source]: https://github.com/hcoona/microsoft-authentication-cli/blob/f2e36bbccbda134ed8aa21f783cd76a9cdbeaf64/docs/architecture/overview.md#design-principles
[security-source]: https://github.com/hcoona/microsoft-authentication-cli/blob/f2e36bbccbda134ed8aa21f783cd76a9cdbeaf64/docs/security/threat-model.md#security-design-tradeoffs
[testing-source]: https://github.com/hcoona/microsoft-authentication-cli/blob/f2e36bbccbda134ed8aa21f783cd76a9cdbeaf64/docs/validation/strategy.md#test-design-and-evidence-selection
