# 0003: Treat Client Registration as an External Dependency

## Context

OAuth native applications are public clients. Their client IDs are public identifiers,
not secrets. A client ID nevertheless refers to an application registration whose owner
controls account types, redirect and broker configuration, permissions, consent,
branding, and lifecycle.

The upstream Azure DevOps path uses a Microsoft-owned Visual Studio public-client
registration. Public Azure DevOps guidance also states that an ordinary Microsoft Entra
application cannot natively support Microsoft-account users for the Azure DevOps
resource. These facts do not prove the current behavior, intended reuse, or support status
of the Visual Studio registration for this fork.

## Decision

Treat client application identity as explicit configuration.

V2 may provide a named Azure DevOps compatibility profile using the existing
Microsoft-owned public-client ID, but:

- the fork does not claim ownership or support for that registration;
- the profile is separate from the authentication core;
- the client ID remains configurable;
- identity or capability changes fail visibly;
- user-facing material does not imply Microsoft sponsorship.

Default enablement of that profile remains excluded, and its general distribution
remains blocked until its account, resource, consent, audit, and branding behavior is
publicly reviewed and validated for the intended hosts.

The historical prerelease exception was decided on 2026-10-28 in the Delivery
Wave entry merged through
[PR #542](https://github.com/hcoona/microsoft-authentication-cli/pull/542), that
the project's prerelease archives (then named `azureauth-unofficial`) may
contain that profile as an explicit
opt-in file. The owner accepts that sign-in, consent, and audit records attribute such
use to the Microsoft-owned Visual Studio application, that Microsoft provides no
support or availability commitment, and that the remaining items of the
[externally owned Client Profile gate](../product/compatibility-and-migration.md#externally-owned-client-profile-gate)
stay open. The bundled file is selected only through an explicit `--profile` argument,
and the package README states these limits. That exception covers no default selection, no other profile, and no supported
release.

### Conditional 1.0.0 distribution

Under [Issue #2523](https://github.com/hcoona/three/issues/2523), select the
existing `visual-studio-legacy-wam.json` as the only externally owned Profile
eligible to ship in `entra-auth-unofficial` 1.0.0. Keep its content unchanged
and require an explicit `--profile` argument. The scope is the Windows 11 x64
package on the project's GitHub Release and the first WinGet listing for that
same asset. Do not require an operator-owned registration for this scoped path
once the applicable Profile and release gates are satisfied. Other versions,
registrations, hosts and distribution channels do not inherit this decision.

This selection is conditional: it does not satisfy the external Profile gate,
claim Microsoft approval or availability, or enable the live release channel.
Record a reviewed disposition of account and resource behavior, reuse and
availability limits, consent and audit attribution, and user-visible branding
before admitting the supported package. The
[1.0.0 qualification protocol](../validation/first-release-qualification.md)
binds host observations to the candidate bytes. The current evidence limits and
remaining [release gates](../validation/strategy.md#release-gates) still apply.
The [exact-archive release disposition](../validation/first-release-disposition.md#evidence-exception-and-remaining-risks)
records the owner's scoped decision on what evidence is sufficient to proceed
with this unchanged Profile. It does not claim Microsoft-authorized reuse,
verify unobserved behavior, or extend selection to another release.
If the WinGet community does not accept the unchanged Profile, stop that
submission and record the reason; do not silently omit or replace the Profile.

#### Client Profile recheck for the 1.0.0 proposal

This proposal fires the `client-profile` trigger of
[`RECHECK-007`](../research/rechecks.yaml). The public
[Azure DevOps Entra OAuth guidance](https://learn.microsoft.com/en-us/azure/devops/integrate/get-started/authentication/entra-oauth?view=azure-devops)
was checked on 2026-12-17 UTC. The rendered page reports `2026-12-16T19:05:00Z`
and source revision `06e408051357689255db11dfa8874366f36f6ba0`. The source
revision is recorded as page metadata; the public rendered guidance is the
observed source. Its relevant claim is:

> Microsoft Entra apps don't natively support Microsoft account (MSA) users for the Azure DevOps resource.

This is general guidance, not either approval or a rejection of the particular
Microsoft-owned Visual Studio registration. The
[Windows account-type probe](../research/experiments/windows-msal-account-metadata.md#observed-msa-token-git-discovery-and-silent-reuse)
observed personal-account acquisition, Azure DevOps Git discovery and
fresh-process silent reuse under the legacy client and broker mapping. The
[real-host results](../research/experiments/real-host-validation.md#results) and
[prior prerelease recheck](../research/experiments/windows-slice-validation.md#registry-evaluation-for-the-bundled-profile-2026-10-29)
bound those observations to their versions, hosts, and existing account state.
They support qualifying the same narrow path rather than assuming an arbitrary
registration satisfies the personal-account journey. They do not establish
Microsoft-authorized reuse, consent/audit/branding acceptance, availability or
support, or runtime behavior of the exact 1.0.0 ZIP. Those dispositions remain
open, including WinGet's distinct review. No new real-account run was made for
this source recheck.

## Consequences

- Reusing the identifier is not treated as handling a secret.
- The compatibility profile has an external availability and governance dependency.
- An independently owned client registration may have different MSA and Azure DevOps
  capabilities.
- Cache namespace and migration must include client application identity.
- Opt-in behavior is explicit selection only. The scoped 1.0.0 selection gives
  no evidence of Microsoft endorsement, support, or future availability.
