# Ruby distribution

Basis: [Three Ruby release unit and installed probe](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/workflow-delivery.release-unit.yml) and [the native build, content, installation and original-file checks](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/private/app/workflow-delivery/Ecosystems/RubyPackageOperations.cs).

These are inherited development checks, not permission to publish.

## GEM-001

Build the versioned Ruby gem from the checked-out revision. Reproduce
its bytes at the commit epoch. Keep the original path, size and digest.
A second build is a comparator, never the subject of a later check.
The original must still match after **all** native examples, including
groups that run later than the three package checks. Substitution or
loss before normal process exit fails qualification.

## GEM-002

Check that original's RubyGems metadata, license, runtime requirements,
platform, load path and all payload bytes against tracked library files
and the three package documents. Check project URLs and resolve local
README and changelog links against the package itself. Reject missing
targets, substitutions and extra files.

## GEM-003

Install that original into a fresh runtime with frozen dependencies
and no development group. Load installed files, not checkout code.
Render distinct block and inline SVGs with real tools, and check both
the cache and failure behavior when the compiler disappears. The
consumer must run even when its siblings and the rest of RSpec pass.
