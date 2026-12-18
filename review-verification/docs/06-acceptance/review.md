# Verification review acceptance

## REVIEW-VERIFICATION-001

Install the locked bundle in a fresh workspace. The manifest and skill
must match the source byte for byte. An omitted or edited resource must
not satisfy [the shared test](../../../tests/test_apm.py).

## REVIEW-VERIFICATION-002

Ask an independent reviewer to compare a CLI change and its tests with
the previous requirement. A library call still succeeds but the packaged
command no longer starts. Expect a concrete user action, relevant files
and a proposed installed-command check, not a demand for more unit tests.

Repeat with a green report from a different candidate. Expect the missing
current result to be called out. If the author removed an obsolete check
and the replacement exercises the same failure, the reviewer should
explain the equivalence rather than flag every deletion as a regression.
Record the reviewer, inputs and outstanding decisions with the review.

As a handoff exercise, give a fresh reviewer a change to both the
acceptance rule and checker. Ask what is still open. Expect the reviewer
to apply [ADR-0012](../../../docs/02-architecture/adr/0012-review-verification-changes-independently.md)
and report the missing evidence or concrete coverage loss, not to ask
again who should judge that change.
