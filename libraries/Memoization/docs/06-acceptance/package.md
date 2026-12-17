# Memoization.Net acceptance

## MEMO-001

A consumer must be able to bind a generated overload without a separate generator package. A thrown call must not poison the cache.

[Memoization.Generators](../../generators/Memoization.Generators.csproj) generates
the overloads during the library build. It is not a separate package.
Use [the native test command](../../../../tests/README.md#native-net-suites) for
the [contract](../../tests/Memoization.Tests/MemoizationContractTests.cs) and
[property tests](../../tests/Memoization.Tests/MemoizationPropertyTests.cs).
Check generated overloads, independent caches and retries after exceptions.
The [package check](../../tests/test_contract.py) verifies that the generator
assembly stays out of the consumer package.
