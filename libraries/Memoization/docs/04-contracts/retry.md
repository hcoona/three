# Serial retry observations

[MEMO-001](../03-requirements/package.md#memo-001) applies to one stable
key in one wrapper. Begin with an empty cache and perform three serial
invocations. An input bit sets the factory's behavior **if it runs**:
zero returns its positive call ordinal; one throws the designated exception.
After a fill, even a one must return the cached value without running the
factory again.

[RetryOracle](../../verification/RetryOracle.tla) restricts
[Invoke](../../specs/SerialCache.tla) by this input. Forgetting the input
history recovers the original step. Keep all eight schedules, including
those with the same observed hits. For each nonempty prefix compare:

- whether the original exception reached the caller;
- the returned ordinal (zero only as a placeholder for a throw);
- the total factory invocations, including failed calls;
- the entry count in an initially private cache.

The [generated overloads](../../generators/MemoizationGenerator.cs)
must publish only a successful fill. Starting a cache entry is not a
commit. In particular, assigning a default value before the factory
finishes can leave a poisoned entry when the factory throws.

The comparison covers the four one-argument overloads on .NET 11 with
a real memory cache, no expiration or eviction and no concurrent users.
It does not imply single-flight behavior or replace the wider arity,
invalidation and concurrency tests.
