# Memoization.Net acceptance

## MEMO-001

Refines [MEMO-001](../03-requirements/package.md#memo-001) via [GenerateSource](../../generators/MemoizationGenerator.cs): the generated GetOrCreate wrapper admits only a completed value. A factory exception leaves a miss for the next serial call.

TLA+: [Invoke](../../specs/SerialCache.tla) → [NoPoison](../../verification/SerialCache.cfg)

Start empty and observe three serial calls for one stable key. A throw
completes a miss without inserting anything; a return fills the cache.
A hit must not run the factory. The [generated wrapper](../../generators/MemoizationGenerator.cs)
uses the cache's success boundary. Compare the independent stateful
[implementation tests](../../tests/Memoization.Tests/MemoizationPropertyTests.cs).
The finite model excludes compaction, concurrent misses and expiration.

The [finite tests](../../tests/test_model.py) require 10 distinct states and
the [negative control](../../verification/CacheFailure.cfg) must violate
`NoPoison`. Completion assumes weak fairness of the finite steps;
it is not a timing guarantee about the environment.

A consumer must be able to bind a generated overload without a separate generator package. A thrown call must not poison the cache.

[Memoization.Generators](../../generators/Memoization.Generators.csproj) generates
the overloads during the library build. It is not a separate package.
Use [the native test command](../../../../tests/README.md#native-net-suites) for
the [contract](../../tests/Memoization.Tests/MemoizationContractTests.cs) and
[property tests](../../tests/Memoization.Tests/MemoizationPropertyTests.cs).
Check generated overloads, independent caches and retries after exceptions.
The [package check](../../tests/test_contract.py) verifies that the generator
assembly stays out of the consumer package.
