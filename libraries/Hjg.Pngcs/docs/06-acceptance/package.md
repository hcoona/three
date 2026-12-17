# IO.Github.Hcoona.Pngcs acceptance

## PNG-001

A reader must recover the original scanlines from a locally written PNG. An empty or malformed signature cannot satisfy the check.

[The package test](../../tests/test_package.py) installs the locally packed
library into a fresh .NET 11 consumer and checks two distinct RGB scanlines.
See the [manual suite](../../tests/README.md) for the separate image corpus and
the limits of the automated check.
