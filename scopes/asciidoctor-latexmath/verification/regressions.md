# Regression evidence to review

For [FR-026](../docs/03-requirements/rendering.md#fr-026), compare
with [the Three baseline](https://github.com/hcoona/three/tree/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath).
Use isolated clones, synthetic documents and private tool homes. The
issue reports describe observations on the original; the tests below
also distinguish successive repairs. These are not release records.

- [#2632](https://github.com/hcoona/three/issues/2632):
  [a compiler with spaces in its path](../tests/integration/compiler_launch_spec.rb).
  Reject an error naming only the last word, a generated path or
  flags. A missing working directory is a separate cause.
- [#2633](https://github.com/hcoona/three/issues/2633):
  seed a disposable checkout's `images/lm-f408b28b1918615a.svg` before
  running the [processor cases](../tests/processors/invariants_spec.rb).
  Both old cases can pass while replacing the seed. Require unchanged
  seed bytes, no other checkout output and two images in temporary state.
- [#2639](https://github.com/hcoona/three/issues/2639):
  [nonzero command exits](../tests/integration/stage_result_spec.rb)
  must not lose stdout, duplicate a summary into stderr, truncate the
  note or point to a deleted log. Test both stage positions.
- [#2641](https://github.com/hcoona/three/issues/2641) and
  [#2642](https://github.com/hcoona/three/issues/2642):
  [block positions, validation and diagnostic files](../tests/integration/render_input_spec.rb).
  Inspect actual names and bytes. A document default equal to the
  requested format cannot establish precedence.
- [#2644](https://github.com/hcoona/three/issues/2644) and
  [#2645](https://github.com/hcoona/three/issues/2645):
  [output-root and diagnostic replacement](../tests/integration/asset_delivery_spec.rb).
  Read generated image paths from a different directory. An open reader
  must still see its old bytes. An unavailable converter retains no PDF.

- [#2647](https://github.com/hcoona/three/issues/2647):
  [extracted README](../tests/integration/package_spec.rb). A repository
  path to the cache contract can exist in the checkout without being
  part of the gem. Do not expand the package to repair a reference.

Keep [the cache-default and inline-syntax discrepancies](../04-contracts/rendering.md#limits)
visible. In particular, do not reinterpret arbitrary formula text as
command configuration. Revisit those boundaries before declaring
interface parity or publishing a new version.
