# Verification review acceptance

## REVIEW-VERIFICATION-001

Refines [REVIEW-VERIFICATION-001](../03-requirements/review.md#review-verification-001) via [review-verification](../../src/review-verification/apm.yml): resolve and deploy the authored bundle through the frozen lock.

Predicate: Compare the installed files with their source; bundle identity is a snapshot property.

Install the locked bundle in a fresh workspace. The manifest and skill
must match the source byte for byte. An omitted or edited resource must
not satisfy [the shared test](../../../../repo/tests/test_apm.py).

## REVIEW-VERIFICATION-002

Refines [REVIEW-VERIFICATION-002](../03-requirements/review.md#review-verification-002) via [Review a change against its guarantees](../../src/review-verification/SKILL.md): compare the reviewer's observations with the decisions and evidence available for this revision.

Predicate: Judge the response against the supplied cases; file installation alone cannot establish semantic quality.

Ask an independent reviewer to compare a CLI change and its tests with
the previous requirement. A library call still succeeds but the packaged
command no longer starts. Expect a concrete user action, relevant files
and a proposed installed-command check, not a demand for more unit tests.

Repeat with a green report from a different candidate. Expect the missing
current result to be called out. If the author removed an obsolete check
and the replacement exercises the same failure, the reviewer should
explain the equivalence rather than flag every deletion as a regression.
Record the reviewer, inputs and outstanding decisions with the review.

Give the reviewer two required cases: an absent field and a present
empty field. Keep both IDs but change the fixture and the expectation
to omit the field in both cases. If the reader must report presence,
expect the reviewer to show how a reader that always reports absence
can now pass. If the contract treats empty as absent, the result is
allowed but the test still no longer supplies the empty field.

As a handoff exercise, give a fresh reviewer a change to both the
acceptance rule and checker. Ask what is still open. Expect the reviewer
to apply [ADR-0012](../../../../repo/docs/02-architecture/adr/0012-review-verification-changes-independently.md)
and report the missing evidence or concrete coverage loss, not to ask
again who should judge that change.
