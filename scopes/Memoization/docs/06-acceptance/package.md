# Memoization.Net acceptance

## MEMO-001

Refines [MEMO-001](../03-requirements/package.md#memo-001) via [GenerateSource](../../generators/MemoizationGenerator.cs): the generated GetOrCreate wrapper admits only a completed value. A factory exception leaves a miss for the next serial call.

TLA+: [Invoke](../../specs/SerialCache.tla) → [NoPoison](../../verification/RetryOracle.cfg)

Start empty and observe three serial calls for one stable key. A throw
completes a miss without inserting anything; a return fills the cache.
A hit must not run the factory. The [generated wrapper](../../generators/MemoizationGenerator.cs)
uses the cache's success boundary. Compare the independent stateful
[implementation tests](../../tests/Memoization.Tests/MemoizationPropertyTests.cs).
The finite model excludes compaction, concurrent misses and expiration.
Keep `ModelBased_NullableMultiArityTokensAndDiscreteExpiration_RefineReferenceModel` for wider input coverage.

[RetryOracle](../../verification/RetryOracle.tla) retains all eight
three-call inputs even when a cache hit makes a choice unobservable.
The [consumer](../../tests/fixtures/Retry.cs.in) uses the tested NuGet
assembly with the memory cache version from the native test lock. Check
the [four observations](../04-contracts/retry.md) after every call:
15 model states including the empty prefix, 14 nonempty prefixes and 96
runtime rows across the four overload families. A failure must leave no
entry even when the next call would have returned the same value.

The [finite tests](../../tests/test_model.py) require 10 distinct states and
the [negative control](../../verification/CacheFailure.cfg) must violate
`NoPoison`. Completion assumes weak fairness of the finite steps;
it is not a timing guarantee about the environment.

A consumer must be able to bind a generated overload without a separate generator package. A thrown call must not poison the cache.

[Memoization.Generators](../../generators/Memoization.Generators.csproj) generates
the overloads during the library build. It is not a separate package.
Use [the native test command](../../../../repo/tests/README.md#native-net-suites) for
the [contract](../../tests/Memoization.Tests/MemoizationContractTests.cs) and
[property tests](../../tests/Memoization.Tests/MemoizationPropertyTests.cs).
Check generated overloads, independent caches and retries after exceptions.
The [package check](../../tests/test_contract.py) verifies that the generator
assembly stays out of the consumer package.
