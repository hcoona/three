# Adapter isolation

Basis: [Prior v2 contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/MicrosoftExtensions.Logging.Xunit/README.md) and [prior v3 contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/MicrosoftExtensions.Logging.Xunit.V3/README.md). This is the group interpretation of the existing pair.

## XLOG-001

The v2 and v3 adapters must remain independently installable with their respective helper interfaces. Sharing source must not raise either adapter's dependency floor or pull in the other generation.
