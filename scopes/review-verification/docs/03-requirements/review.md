# Verification review

Basis: [Independent review decision](../../../../repo/docs/02-architecture/adr/0012-review-verification-changes-independently.md#decision) and the [APM consumer contract](../../../../repo/docs/02-architecture/apm-packages.md#source-and-consumer).

## REVIEW-VERIFICATION-001

A fresh consumer must receive the authored skill and manifest, not stale or partial resources.

## REVIEW-VERIFICATION-002

Check the full change against prior guarantees. Identify a lost consumer observation or stale result even when the candidate's own checks pass.
