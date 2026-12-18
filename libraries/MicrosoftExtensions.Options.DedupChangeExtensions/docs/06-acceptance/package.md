# MicrosoftExtensions.Options.DedupChangeExtensions acceptance

## OPTIONS-001

Refines [OPTIONS-001](../03-requirements/package.md#options-001) via [OnChangeDedup](../../src/OptionsDedupChangeExtensions.cs): compare the actual subscriber trace with the serial snapshot projection; registration and overlapping callbacks have separate limits.

TLA+: [SerialNext](../../specs/SerialOracle.tla) → [Ordered](../../verification/SerialOracle.cfg)

Compile an independent subscriber against the packed extensions. Compare observed serial callbacks with the bounded [callback cases](callbacks.md); a missing history must not pass.

See the [callback observations](../../docs/06-acceptance/callbacks.md) for the
difference between candidate policies and a serial comparison against this
library. Moving the package does not implement the proposed replacement
in [#1793](https://github.com/hcoona/three/issues/1793).
