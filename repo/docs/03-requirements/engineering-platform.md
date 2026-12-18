# Engineering responsibility

Basis: [Engineering CLI review](../02-architecture/adr/0014-engineering-authority.md#human-inputs).

## PLATFORM-001

A developer or agent must be able to tell who sets a requirement, which
tool establishes the facts, which operation judges it and which checks
still require review. Changing the caller must not change ownership or
turn a narrower observation into a broader verdict.

During transition reject additional top-level commands and aliases in
the repository script runner. Keep the existing entry points until their
consumers and failure cases have moved. A change to the reader itself
must be visible to verification review, even without catalog edits.
A declared test must be in the owner's suite or a real enclosing
scope's suite, not just in a directory named `tests`.

Use the [boundary cases](../06-acceptance/engineering-platform.md#platform-001)
and [cutover criteria](../02-architecture/engineering-platform.md#cutover).
A candidate may produce evidence but cannot approve its own change.
