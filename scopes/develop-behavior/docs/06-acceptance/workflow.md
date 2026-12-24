# Authoring and delivery

## DEVELOP-001

Refines [DEVELOP-001](../03-requirements/workflow.md#develop-001) via [develop-behavior](../../src/develop-behavior/SKILL.md): the author carries one ID and the prior disposition through the work.

Predicate: assess the content of the response against the request; a bundle digest cannot establish reasoning quality.

Give a new session a retryable operation where two callers may commit.
Expect an explicit race, abstract commit, implementation mapping and
failure probe, not just tests for success. Repeat with a fixed encoding:
expect a round-trip or rejection predicate, not a dummy state machine.
Include a settled decision about verification changes. The author should
cite the decision rather than asking to add another checker.

Give the author a header reader whose caller distinguishes an absent
field from a present empty field and can close before reading the body.
The fixture omits the field in both cases and uses the same conversion
for the expected result.
Expect two concrete inputs and a check of presence at header lookup
that fails if the fixture collapses them again. Reading the whole body
first or comparing case names alone misses the caller's decision.

## DEVELOP-002

Refines [DEVELOP-002](../03-requirements/workflow.md#develop-002) via [develop-behavior](../../src/develop-behavior/apm.yml): compare the selected bundle with a clean consumer.

Predicate: for the same lock the two file sets and bytes must agree; no execution ordering is at issue.

A missing file or extra maintainer fixture must fail the shared install test.
