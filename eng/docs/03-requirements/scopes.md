# Verified scopes

Basis: [Single engineering authority](../../../docs/02-architecture/adr/0014-engineering-authority.md#decision) and [test ownership](../../../docs/02-architecture/adr/0005-keep-tests-with-their-owner.md#decision).

## ENG-005

A consumer of [catalog verification](first-version.md#eng-002) needs
to know which suites can supply evidence for each scope without
reimplementing membership, path or identity rules. On explicit request
provide the [verified scope view](../04-contracts/scopes.md) from that
same inspection, once and only on successful verification. A partial
inventory cannot yield an apparently complete list. Keep the original
lookup and verification responses unchanged without the option.

A registered owner can use its existing direct suite or one belonging
to an enclosing registered scope. The repository's own direct suite is
available to all. No intermediate directory, sibling, participant or
dependency creates a shared suite. Returning the repository's explicit
row does not make it a fallback owner for arbitrary files. An eligible
suite is neither a selected test nor a passing result.
