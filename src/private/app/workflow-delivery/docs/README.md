# Workflow Delivery Records

This portal routes the internal application's requirements, design, native
integration evidence and historical audit readers. It is navigation, not a
second authority or a support/operation grant. The
[application README](../README.md) owns current commands and limitations;
[agent handoff](agent-handoff.md) routes work and retained operation bounds.

## Normative Hierarchy

| Concern                                                                                                              | Current authority                                                                                                                                                                                                                                                                                                             |
| -------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Required behavior and non-goals                                                                                      | [Requirements](requirements.md)                                                                                                                                                                                                                                                                                               |
| Architecture and trust boundaries                                                                                    | [High-level design](high-level-design.md)                                                                                                                                                                                                                                                                                     |
| Component responsibilities, domain values and routes into selection, qualification, CI, Release and execution scopes | [Middle-level design](middle-level-design.md)                                                                                                                                                                                                                                                                                 |
| Ecosystem-specific facts, callers and destinations; Official channel scope and CLI payload tables                    | [.NET/NuGet](integration/dotnet.md), [Node/npm](integration/node.md), [Python](integration/python.md), [Ruby](integration/ruby.md), [GitHub Releases](integration/github-release.md), [browser stores](integration/browser-store.md), [Cloudsmith APT](integration/cloudsmith-apt.md), [common tables](integration/common.md) |
| Current positive work authorization                                                                                  | [Repository Delivery Wave](../../../../../docs/delivery-wave.md)                                                                                                                                                                                                                                                              |
| Repository review and record lifecycle                                                                               | [Governance](../../../../../docs/governance/governance-system.md), [record policy](../../../../../docs/governance/record-system.md)                                                                                                                                                                                           |

Requirements govern current design. Native source findings and observations
retain their actual evidence level; merge does not expand their environments or
turn them into operation permission. Unsupported necessary native capabilities
remain unsupported. Internal historical formats need no compatibility reader.

For a nonnormative specification independent of the implementation, see
[business decisions and finite TLA+ models](design/business-semantics.md) and
its white-box decomposition into
[component and bilateral port contracts](design/component-contracts.md).
Together they cover the five CI and Release journeys, internal port boundaries,
and assumptions about native systems.

The [decision to plan adopted verification in CI](adr/0001-adopted-verification-in-ci.md)
explains the common contract used by model checks, oracle conformance and
boundary replay and links to their owning designs.

## Native Integration Evidence

Read a record when changing or reviewing the integration it supports, or when a
native contract test that names it fails. Pin changes are guarded by those
tests; the remaining rechecks are the service and decision-time checks the
records name.

| Integration                     | Source and bounded observations                                                                                                             | Read when                                                                                                               |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Git and managed inputs          | [Git facts](research/git-native-facts.md), [MSBuild items](research/msbuild-native-items.md), [NBGV inputs](research/nbgv-native-inputs.md) | Changing Git comparison/path reading, the control-test resource query or NBGV input mapping                             |
| PNPM and Node                   | [PNPM planning and execution](research/pnpm-native-planning.md)                                                                             | Changing the [Node integration](integration/node.md) or the PNPM pin                                                    |
| Python planning and preparation | [Native planning](research/python-native-planning.md)                                                                                       | Changing Python planning facts, the UV/PyPA pins or the pytest query in the [Python integration](integration/python.md) |
| Python package execution        | [Packaging assessment](research/python-native-packaging.md)                                                                                 | Changing Python package preparation, build or consumers                                                                 |
| Native publishers               | [NuGet](research/nuget-native-publisher.md), [Python](research/python-native-publisher.md), [Ruby](research/ruby-native-publisher.md)       | Changing that ecosystem's Release publisher, observation or completion                                                  |
| Registry support                | [GitHub Packages registries](research/github-packages-supported-registries.md)                                                              | A destination decision relying on the supported ecosystem matrix                                                        |

The Python package record preserves failed output adoption and spent lifetimes
beside later bounded success. Neither tool readiness nor corrected source
retroactively qualifies a failed generation. Ordinary changed-source/native
runner qualification and independent hosted reconciliation remain separate
from local observations and from completed publication campaigns.

## Retained Campaign Evidence

Read the campaign records only to interpret or audit a closed campaign, or when
the [handoff](agent-handoff.md#authorization-and-closed-campaigns) limits route
to them; they are not current behavior. The
[historical readers](validation/historical-readers.md) locate actual producers,
the failed Python native generation and
[retired campaign records](validation/historical-readers.md#retired-campaign-records).
Git retains the original studies, protocols, publication results and recovery
evidence; current native publisher records retain applicable source/recheck
boundaries. Completed local graph, planning-input, package and Node execution
observations, plus unadmitted contraction observations, are indexed separately
as [retired local qualification records](validation/historical-readers.md#retired-local-qualification-records).
The HLD retains the current Windows assumption; an old observation does not
qualify changed source or tools.

## Historical Source Rule

All campaigns remain closed, with original failures, spent ceilings and separate
producer/control/fixture identities. Current audit readers recover their actual
historical source; they do not invoke a current compatibility/replay service.
Unavailable required originals remain a limitation. Current source acceptance
supplies no publication, dispatch, authentication or administrative authority.

Retired Workflow Delivery records, including the pre-contraction glossary,
slice LLDs, former designs, requirements, migration policy and campaign
protocols, are indexed with commit-pinned links in the
[historical record index](validation/historical-readers.md#retired-records).

These records cannot fill a current design gap or revive a retired requirement.
Use an explicitly admitted V3 extraction/revalidation before reusing any v1/v2
mechanism. Git and PR/Issue carriers retain chronology rather than current-page
retry histories or a second work ledger.
