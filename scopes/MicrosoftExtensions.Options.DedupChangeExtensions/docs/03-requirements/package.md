# MicrosoftExtensions.Options.DedupChangeExtensions requirements

Basis: [Inherited MicrosoftExtensions.Options.DedupChangeExtensions contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/README.md). This is a prior product baseline, not a new user decision.

## OPTIONS-001

A subscriber must not receive an extra callback for an unchanged effective snapshot in the supported serial histories. Keep named subscriptions separate. Do not infer correctness of overlapping invocations from serial runs.
