# Serial append contract

For [RING-001](../03-requirements/package.md#ring-001) start from an
empty bounded sequence of positive capacity. With a non-mutating
subscriber and one caller, `Add(value)` exposes the old sequence followed
by the new value, dropping the oldest element if and only if full. In
that case invoke the subscriber once with the dropped element and the
**updated** logical contents. Returning from the subscriber does not
change the sequence. Repeated equal values still count as separate adds.

See [the broader checks](../06-acceptance/validation.md) for exceptions,
reentrant mutation and enumerators. This contract does not promise
thread safety, dispatch latency or termination of user callback code.
