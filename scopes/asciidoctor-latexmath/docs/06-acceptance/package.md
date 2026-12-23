# Three checks of the same gem

## GEM-001

Refines [GEM-001](../03-requirements/package.md#gem-001) via [GemBuild](../../tests/support/gem_build.rb): compare the version to Git via NBGV, seal the build and compare its bytes with the separate [fixed-epoch reproduction](../../Rakefile). Recheck the original at [suite completion and normal process exit](../../tests/integration/package_spec.rb) even if the package group has already passed.
TLA+: [Build](../../specs/GemDelivery.tla) → [Exact](../../verification/GemDelivery.cfg)

## GEM-002

Refines [GEM-002](../03-requirements/package.md#gem-002) via [contents](../../tests/support/gem_build.rb): the Git inventory precedes comparison with the [package contents](../../tests/integration/package_spec.rb), including metadata URLs and simple relative links against extracted members, with the original checked before and after.
TLA+: [Check](../../specs/GemDelivery.tla) → [Exact](../../verification/GemDelivery.cfg)

## GEM-003

Refines [GEM-003](../03-requirements/package.md#gem-003) via [consume](../../tests/support/gem_build.rb): observe installation, [loaded feature origins](../../tests/fixtures/consumer.rb), cold SVG files and [later requests](../../tests/support/recovery.rb) against the sealed original.
TLA+: [Check](../../specs/GemDelivery.tla) → [Exact](../../verification/GemDelivery.cfg)
