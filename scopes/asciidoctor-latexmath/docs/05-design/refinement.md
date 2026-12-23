# From document requests to observed files

Follow the [contract](../04-contracts/rendering.md) and the
[case inventory](../../tests/test_latexmath_models.py). The inherited
[rendering models](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/docs/architecture/render-models.md) use
symbolic byte identities. Keep the original configurations, including
historical policies that are **not** the implementation policy.

## Decisions and publication

[RenderDecisions](../../specs/RenderDecisions.tla) separates command,
family and obsolete shared-cache projections. The implementation uses
the command projection. Attribute resolution and tokenization have no
publication effect. [CacheKey](../../lib/asciidoctor/latexmath/cache/cache_key.rb)
realizes the key and stem projections; distinct representative inputs
assume no full digest collision. The finite checker independently
compares key equality, target compatibility, bypass, installed tools
and external stage plans.

[CacheProtocol](../../specs/CacheProtocol.tla) starts with three clients
and an empty cache. The middle request can vary family, command or
bypass. [DiskCache](../../lib/asciidoctor/latexmath/cache/disk_cache.rb)
holds flock through lookup and store. Each failed nonblocking try
stutters until acquisition or the fifth failure. Temporary writes
stutter; replacing artifact then metadata realizes the two publication
actions. A reader validates both under the lock. Interruption and damage
can leave a miss, not permission to use unchecked bytes. The model
checks safety, not fairness of the kernel lock or durable crash recovery.

[OutputProjection](../../specs/OutputProjection.tla) covers two live
references in one document or three successive builds at a shared
target. Resolve parent aliases while retaining the identity of the
leaf to be renamed. Reserve explicit claims before rendering; remember
automatic names on success. Reuse matching regular bytes on a hit;
otherwise copy to a sibling and rename. This rename, or retaining an
already matching target, realizes completion. The selected cache file
must stay stable during materialization after unlocking. Individual
renames do not make a multi-file transaction.

## Observable histories

Each table below is a finite specification input to Ruby. Pytest runs
TLC on the current sources, checks state counts and temporal completion,
and compares all terminal rows including multiplicity, independent of
output order. A separate oracle checks each prefix or completed step.
Weak fairness means the next modeled operation eventually runs. Native
observations assume process responses, ordinary local files and successful
cleanup. A finite trace match is not a proof for arbitrary scripts.

| Model | Input domain and commit point | Implementation observation |
| --- | --- | --- |
| [ToolRecovery](../../specs/ToolRecovery.tla) | Nine seed states × missing or exiting compiler × two policies. Each Request completes one new document. Restore the compiler, then remove it and damage the target. | [Installed probe](../../tests/support/recovery.rb) independently encodes FR-011, counts spawn attempts, observes continuation, files, open handles, metadata and checksums for [36 histories](../../verification/recovery.json). |
| [StageRun](../../specs/StageRun.tla) | Three formats; success or exit/expiry at each required command. A three-unit budget loses one per completed command. Failure ends the prefix. | [43 rows](../../verification/stages.json) compared with [actual stage selection](../../tests/integration/stage_result_spec.rb) using controlled commands and clock. Check argv, remaining time, policy, retained log, escaped full streams and nonpublication. The native process tests cover signals and pipes. |
| [AssetDelivery](../../specs/AssetDelivery.tla) | Relative, output-root or redirected image; SVG/PNG, retention and missing converter. Compile, choose, commit; on success replace stale bytes on a later hit. | [24 histories](../../verification/assets.json) exercise [real convert_file](../../tests/integration/asset_delivery_spec.rb) with controlled bytes. The old debug handle must not change. An absent converter keeps the old target and can retain source/log only. Debug and final files commit separately. |
| [ConversionLog](../../specs/ConversionLog.tla) | Two serial documents, each empty, failed, one large expression, two equal expressions or mixed. Observe per request, flush per document, retain process census. | [25 histories](../../verification/logs.json) compare [commands and actual logger records](../../tests/integration/conversion_log_spec.rb). Count nine lookups once, not per node. Failure does not publish, increment renders or create a success line. |
| [GemDelivery](../../specs/GemDelivery.tla) | Ten profiles, any order of three checks after Build. FinishSuite observes the file after all examples. Close also requires unchanged bytes at exit and the independently stated check set. | [GemBuild](../../tests/support/gem_build.rb) binds a single original by path, length, device, inode, link count and digest. Each [example](../../tests/integration/package_spec.rb) verifies it before and after. The [three witnesses](../06-acceptance/package.md) are required separately by the repository assessor. |

Build runs once in the RSpec suite setup, not during dry discovery.
The open original prevents inode reuse. Group completion is **not**
qualification. A suite hook checks the file after all ordinary examples.
A guard registered at setup measures it again on normal Ruby exit, after
reporting and any exit callbacks registered by examples. Only the owning
process does this. Both records name the original and CI invocation.
A changed or missing original can invalidate a green example report;
the native exit and errors outside examples count independently. This
assumes normal Ruby shutdown, no external writer and no post-guard
mutation. Review the [late controls](../../verification/regressions.md)
before relying on the result.

The build reproduces the original with fixed commit time. It checks
the version against the candidate Git identity, compares RubyGems payload
bytes with Git's library inventory and the package documents, and installs
the original with frozen runtime dependencies. The
[consumer](../../tests/fixtures/consumer.rb) runs without Bundler or a
source load path. Inspect real block and inline SVGs and their caches,
a nested output and warm repair, a real child exiting 7 and the recovery
histories. A rebuild is only a comparator. Refuse a missing consumer,
a missing license, loading from the checkout, or replacing the original
even with a byte-identical copy. Trust the checkout and private scratch;
the seal is not authentication against a malicious test process.
