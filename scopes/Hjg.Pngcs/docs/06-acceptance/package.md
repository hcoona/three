# IO.Github.Hcoona.Pngcs acceptance

## PNG-001

Refines [PNG-001](../03-requirements/package.md#png-001) via [ReadRow](../../src/PngReader.cs): a fresh reader decodes both distinct RGB scanlines produced by the package consumer.

Predicate: Compare the shape, signature and exact sample values of one encoded image with its input. No scheduler or live corpus is involved.

A reader must recover the original scanlines from a locally written PNG. An empty or malformed signature cannot satisfy the check.

[The package test](../../tests/test_package.py) installs the locally packed
library into a fresh .NET 11 consumer and checks two distinct RGB scanlines.
See the [manual suite](../../tests/README.md) for the separate image corpus and
the limits of the automated check.
