# Renderer integration

Basis: [Inherited hexo-renderer-asciidoc contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/hexo-renderer-asciidoc/README.md). This is a prior product baseline, not a new user decision.

## HEXO-001

A consumer of the tarball must be able to use registered, named and default async renderers. In the supported pipeline, equivalent input must yield equivalent rendered HTML. Reject missing entry points and raw AsciiDoc in the linked example.
