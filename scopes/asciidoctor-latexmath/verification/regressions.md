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

- [#2648](https://github.com/hcoona/three/issues/2648): with the shared
  temporary path masked by a disposable directory, hold digest.lock and
  run both [DiskCache examples](../tests/cache/cache_key_contract_spec.rb).
  They must pass without touching the held file or leaving a cache.
- [#2649](https://github.com/hcoona/three/issues/2649) and
  [#2650](https://github.com/hcoona/three/issues/2650):
  [effective inputs](../tests/integration/effective_values_spec.rb).
  Exercise both orders of a later line with and without U+FEFF, including
  a warm read. Invalid effective booleans must not behave like missing
  values. Shadowed settings must not prevent a valid override.

## Late package changes

Use only an isolated test clone and fresh private temporary directory.
After the [package group](../tests/integration/package_spec.rb), add
a passing example that replaces the retained original with a byte-for-byte
copy or removes it. The suite must report an outside-example error and
exit nonzero even with all examples green. Moving the replacement into an
exit callback registered in that example can leave the JSON summary green
as well: the final guard must still fail the process. Without substitution,
the build, contents, reproduction, consumer, suite and final records must
name the same original. Neither the package group nor the suite hook alone
can stand in for process completion.

Keep [the cache-default and inline-syntax discrepancies](../04-contracts/rendering.md#limits)
visible. In particular, do not reinterpret arbitrary formula text as
command configuration. Revisit those boundaries before declaring
interface parity or publishing a new version.
