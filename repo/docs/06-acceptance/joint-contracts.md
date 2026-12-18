# Joint contract acceptance

## JOINT-001

Refines [JOINT-001](../03-requirements/joint-contracts.md#joint-001) via [CheckParticipants](../../../scopes/eng/src/Ownership.cs): the schema checks the declaration, then the reader resolves component identities after conflicts and keeps the contract separate from its participants.

TLA+: [Decision](../../specs/JointContracts.tla) → [ExactDecision](../../verification/JointContractOracle.cfg)

Use the [typed export cases](../../tests/test_catalog.py) and
[CLI comparison](../../../scopes/eng/tests/test_eng_cli.py). The oracle enumerates
12 independent snapshots, not a sequence of edits. Start with `Orders` in
`Store`, a standalone `Billing` and a joint contract `Paid`.

| Change | Expected observation |
| --- | --- |
| Reverse the two participant references | Both orders resolve to the same two components; neither changes membership. |
| Add `tests/Verify.csproj` | Its owner is `Paid`, its primary flag is false and the participants keep their identities. |
| Replace a participant with a Group Path or an unknown ID | Reject the contract and catalog with `invalid-participant`. |
| Give a second component the same native ID | The ambiguity prevents a successful reference. |
| Supply only one participant, repeat it, add a member, give the contract a primary or put a project outside tests | Reject the declaration at catalog evaluation. |
| Remove the last member of `Store` | Reject even if the group still has tests. |
| Declare a component, group or second joint contract under `Paid` through another map | Report a root conflict; do not return a successful owner for either boundary. |

[AllowContractMembers](../../verification/AllowContractMembers.cfg) and
[TrustParticipantNames](../../verification/TrustParticipantNames.cfg) must
violate `ExactDecision` in an initial state. The [installed reader](../../../scopes/eng/tests/test_eng_delivery.py)
also checks a normalized Python ID. The [boundary cases](../../../scopes/eng/tests/Eng.Tests/BoundaryTests.cs)
cover two contracts referencing the same components. Check the
[documentation routes](../../tests/test_acceptance.py) separately.

During review verify that each declared participant actually contributes
to the contract and each local project is needed to verify it. A product
hidden inside a helper or an unrelated participant with a valid ID cannot
be ruled out from paths and IDs alone.
