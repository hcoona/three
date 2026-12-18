# MicrosoftExtensions.Logging.Xunit requirements

Basis: [Inherited MicrosoftExtensions.Logging.Xunit contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/MicrosoftExtensions.Logging.Xunit/README.md). This is a prior product baseline, not a new user decision.

## XLOG-V2-001

A v2 application must be able to consume the corresponding logger with its own output helper. It must not require the other xUnit generation or a higher minimum than the documented dependency floor.
