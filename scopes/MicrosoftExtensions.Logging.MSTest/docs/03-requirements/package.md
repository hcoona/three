# MicrosoftExtensions.Logging.MSTest requirements

Basis: [Inherited MicrosoftExtensions.Logging.MSTest contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/MicrosoftExtensions.Logging.MSTest/README.md). This is a prior product baseline, not a new user decision.

## MSTLOG-001

A package consumer must be able to construct the MSTest logging provider. Forward enabled messages to the test context without exposing filtered messages.
