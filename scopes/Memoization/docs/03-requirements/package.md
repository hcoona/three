# Memoization requirements

Basis: [Inherited Memoization contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/Memoization/README.md). This is a prior product baseline, not a new user decision.

## MEMO-001

For one memoized delegate and a stable key without expiration or eviction, a throwing synchronous invocation must not supply a cache entry. A subsequent successful call can populate it and a hit must reuse it. Concurrent single-flight execution is not promised.
