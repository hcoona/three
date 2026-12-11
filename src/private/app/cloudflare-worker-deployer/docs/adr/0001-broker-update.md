# Bind a deployment call to its own Worker version

## Context

The owner fixed two Worker identities, one deployment target, administrator
bootstrap using `cf`, a Deployer-held Cloudflare token scoped to that Broker,
and a dedicated protected GitHub OIDC deployment job. The job activates a
reviewed bundle using approved configuration and records source revision,
Worker version and deployment ID. The administrator retains a recovery path.
These constraints come from [#2351](https://github.com/hcoona/three/issues/2351),
[#2350](https://github.com/hcoona/three/issues/2350) and the
[original accepted Wave](https://github.com/hcoona/three/blob/ae62ae996a6e602a00b19b489529770ff6cca4b8/docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker).

The public promise leaves room for several protocols. Two calls can ask for
the same reviewed bytes. The public contract can accept either version of those
bytes as long as the record names the actual activation. The source revision
alone therefore cannot identify which call produced a particular deployment.

## Decision for this model

1. Give admission the authenticated caller classification and the reviewed
   revision, bundle and configuration. Select the sole Broker target at the
   Deployer. Treat a request that proposes a different target or configuration
   as ineligible. This choice expresses the review boundary without fixing a
   token library, claim encoding or artifact format.
2. Keep the provider's upload and activation as distinct actions. Pin the
   returned version to the particular upload call. Address the activation to
   the Broker with that version. Record the source revision, that version and
   the deployment ID only from the corresponding completed activation.
   Logical call identity models request/response association. It can be
   supplied by the transport and local context.
3. Let independent jobs interleave. The model permits a lost activation reply
   to leave the caller without a success record while the platform applies
   the command. Operator recovery selects a previously designated known-good
   version directly, including when the initiating job has stopped.

Cloudflare documents distinct upload and deployment operations, version
retention and propagation delays. The model chooses a deployment with a single
entry at full traffic allocation and interprets that selection at the control
plane. The [HTTP contract](../contracts/README.md#routine-deployment-and-administrator-recovery)
requires confirmation of that exact allocation. Restore assumes the version remains eligible and its bindings and
resources remain compatible. These are conditions on the design, not
observations of a configured account. [Versions and deployments][cf-versions]
and [rollbacks][cf-rollback].

## Consequences and alternatives

With two calls for identical content, allowing either upload reply passes
the L0 test on that fixture. The very same behavior fails the L1 test when
a call sends a version from its peer's upload. This is the additional
architecture decision that lets each caller correlate replies locally.
Using the latest deployment ID for a source revision can then be rejected
even when both jobs use identical bytes. The [paired checks](../models/README.md#counterexamples-and-witnesses)
keep this distinction reproducible.

Recovery and outstanding commands have separate owners. TLC can first select
v1, then send a command for v2 and time out, restore the known-good v0, and
finally apply the outstanding command so v2 becomes current. The operator
really did restore v0. Keeping it current against older in-flight commands
would be a stronger owner requirement. An ordinary lock around local response
handling gives no evidence that a remote command has finished.

The owner selected low-frequency roll-forward releases for the
[deployment HTTP contract](../contracts/README.md#routine-deployment-and-administrator-recovery).
A reviewed forward fix is the routine response to a bad release. An
in-flight command can finish. When an ambiguous outcome needs privileged
reconciliation, the administrator can inspect the provider history and use
the separate break-glass path. The deployment job has no rollback operation.

The split into outside, protocol and component views follows the [VDD
guide][vdd]. The interface projections and deliberate faults draw on the
[TLA+ tree of specifications][tree]. This record uses the context, decision
and consequences structure in the [Helix ADR examples][adr].

[cf-versions]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/workers/versions-and-deployments/index.mdx
[cf-rollback]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/workers/versions-and-deployments/rollbacks.mdx
[vdd]: https://github.com/informalsystems/vdd/blob/2a05d879c653a7d06e5475cd417094c7500c3ed9/guide/guide.md
[tree]: https://github.com/paralin/tla-skill/blob/2ce1ea7f3f2a4131ac86a4b89d6b685f03ee0552/skills/tla/references/whole-program.md
[adr]: https://github.com/jm424/helix/blob/82600879ce026c967eada162b9380021270009f5/docs/adr/0000-template.md
