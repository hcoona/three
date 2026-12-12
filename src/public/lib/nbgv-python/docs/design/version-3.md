# nbgv-python 3.0 design

This is the target for the [3.0 migration](https://github.com/hcoona/three/issues/2400).
The [package README](../../README.md) and [Hatch integration](../architecture/hatch-integration.md)
describe the implementation. Work package A implements the version projection and
configuration described below.
The [candidate models](semantic-model.md) retain alternatives and failure cases.
This design selects the version projection contract for A and sets integration
boundaries for B through E. Each workstream owns the detailed compatibility
decisions within its boundary. Record declined changes and their consequences
on the corresponding issue.

## One path to the package version

A package author needs the wheel, sdist and generated Python version to agree.
An API caller investigating a build also needs the original NBGV payload.
Keep these journeys separate at the normalization boundary.

1. The runner executes NBGV once per evaluation. NBGV owns Git history,
   path filtering, height and field values. Keep raw JSON, aliases, the full
   checkout `GitCommitId` and `PublicRelease` available through the existing
   mapping. Forwarding and raw retrieval do not apply Python package policy.
2. Resolve the checked-in Hatch settings and select the raw field. Validate
   the source facts needed by that field. Use one shared projection for
   `SemVer2` (the default), its aliases and `NpmPackageVersion`. B owns
   admission of other selectors. Never silently switch fields after a rejection.
3. Interpret the source vocabulary **before** calling
   `packaging.version.Version`. Construct a PEP 440 candidate from admitted
   components. Delegate validation, canonical spelling, decomposition and
   comparison to packaging. This avoids interpreting SemVer `1.2.3-1` as a
   post-release or `preview` as an unconditional alias of `rc`.
4. Return the canonical string to Hatch and to `normalized_version`. Bind
   `version` to the exact selected input and preserve `Version` as the .NET
   value. Compute the tuple and any file from the same evaluation. Reject
   unsupported configurations or source values before writing a file.
   Identify the setting, field and reason, with a supported alternative where
   available. Preserve typed normalization errors and Hatch's chained
   `RuntimeError` boundary.

Keep the exported string helper usable without a checkout. For SemVer2-family
fields apply the strict public-input grammar with default settings. A string
alone supplies no authority to infer a commit, promotion or height. A suffix
requiring that context needs the payload path. Preserve explicit PEP 440
parsing for callers supplying Python versions. A must document the field
dispatch for the helper and prevent a Hatch alias or template fallback from
bypassing the selected projection. No extra Git parser, dynamic callbacks or
second version calculator is needed.

## A. Version projection contract

### Default and explicit vocabulary

Use the three components emitted in `SemVer2`, including a zero patch when
NBGV pads a two-component recipe. A public build admits the final release,
one numbered phase or `dev.N`. Here `N` is a SemVer numeric identifier, including
zero, without leading zeroes. Use the effective numeric value already in
the input. Do not substitute height a second time.

| Source at base 1.2.3                      | Default result                   | Reason                                                    |
| ----------------------------------------- | -------------------------------- | --------------------------------------------------------- |
| `1.2.3`                                   | `1.2.3`                          | Final                                                     |
| `-alpha.0`, `-beta.1`, `-rc.2`            | `1.2.3a0`, `1.2.3b1`, `1.2.3rc2` | Ordered phases                                            |
| `-dev.4`                                  | `1.2.3.dev4`                     | Python development order                                  |
| `-alpha`, `-preview.2`, `-pre.1`, `-ci.1` | Reject                           | Explicit configuration needed                             |
| `-1`, `-post.1`, `-r.1`, `-rev.1`         | Reject                           | Never promote a prerelease to a post-release              |
| `-beta.1.0`, `-beta.1.dev.2`              | Reject                           | Additional prerelease components are outside this grammar |

This example progresses through alpha, preview and release candidate.

```toml
[tool.hatch.version]
source = "nbgv"

[tool.hatch.version.nbgv]
version-field = "SemVer2"
channel = "local"

[tool.hatch.version.nbgv.prerelease]
alpha = "alpha"
beta = "preview"
rc = "rc"
allow-implicit-zero = false
```

Each key names a target stage. Its value **replaces** the single source
label for that stage. Omitted labels default to `alpha`, `beta`, `rc`
respectively. Thus `preview.2` becomes `b2` and `beta.2` is rejected in this
example. After overlaying settings, validate the whole table even for final
versions. Require three distinct lowercase ASCII letter strings in strictly
increasing ASCII order from alpha through rc. Reserve `dev`, `post`, `r` and
`rev`. Reject unknown keys, invalid types and unsupported channels. No
case folding, numeric extraction from labels or extra aliases.

With `allow-implicit-zero = true`, a bare configured label exclusively takes
number zero for that stage. Reject its explicit `.0`, including a height
that resolves to zero. Positive numbers are unchanged. The default is false.
Both modes require a number for `dev`. The prerelease table applies only to
the SemVer2 family. Reject it on incompatible fields.

For a fixed valid vocabulary, epoch and release core, public phases and final
must preserve [SemVer precedence](https://semver.org/spec/v2.0.0.html#spec-item-11)
in both directions after ignoring build metadata. `dev.N` uses
[Python development ordering](https://packaging.python.org/en/latest/specifications/version-specifiers/#summary-of-permitted-suffixes-and-relative-ordering)
below all alpha versions and increases with N. Exclude it from comparisons
by ASCII phase name. No cross-configuration ordering or uniqueness guarantee
applies. For example, if an earlier `preview.2` was distributed as `rc2`,
neither `b2` nor `rc1` advances that index. Choose a higher available version
such as `rc3` or advance the release core before migrating.

### Source and commit identity

Require a found version file and consistent JSON facts for packaging.
Read `VersionOptions.Version.VersionHeightPosition`, `VersionHeight`,
`VersionHeightOffset`, `PublicRelease`, `PrereleaseVersionNoLeadingHyphen`,
the selected field and its build metadata. Missing required facts or an
inconsistent suffix must fail with context. Treat the NBGV null height
position as a fixed version. Honor NBGV's zero-height clamp on Build and
Revision. Reject a negative effective height when used, including a negative
prerelease substitution. An omitted or zero epoch produces the same canonical
version. A positive configured epoch applies once.

For public builds the prerelease must match the structured prerelease.
For other builds require exactly one additional trailing identifier consisting
of the configured alphabetic prefix (default `g`) and a hexadecimal version
commit abbreviation. Check the prefix before treating the remaining characters
as hex. Keep the identifier intact, including any leading zeroes, as the
first local segment. Use the emitted version identifier even when the checkout
has moved since the last version-affecting commit. Never use digits from it as
a phase number. Keep the raw checkout identity separately for consumers.
Explicit build metadata follows the identifier in source order, with PEP 440
local normalization. Reject unrepresentable metadata instead of dropping it.
Metadata and abbreviated identifiers cannot guarantee global uniqueness.

The repository [CLI pin](../../../../../../.config/dotnet-tools.json) for
this design is 3.11.202-beta. Its
[VersionOracle](https://github.com/dotnet/Nerdbank.GitVersioning/blob/8ee7630ec8bfe2ac90d411dd5991b1f95ac972f5/src/NerdBank.GitVersioning/VersionOracle.cs#L80-L137)
tracks the checkout and version commits separately. The
[SemVer2 suffix](https://github.com/dotnet/Nerdbank.GitVersioning/blob/8ee7630ec8bfe2ac90d411dd5991b1f95ac972f5/src/NerdBank.GitVersioning/VersionOracle.cs#L581-L601)
uses the latter. In a local Linux clone at
[`f721c93c`](https://github.com/hcoona/three/commit/f721c93c8a4f0bbeaa0f76e8765d5872f999ee4b),
the following read-only query returned `GitCommitIdShort=f721c93` and
`SemVer2=1.2.3-dev.177.gbe27895`. With `--public-release=true` it returned
`1.2.3-dev.177`. This is a bounded CLI observation. The older candidate's
single-commit abstraction cannot justify deriving the suffix from checkout HEAD.

```sh
dotnet tool run nbgv get-version --format json --public-release=false --project src/sample/nbgv-hatch-demo
```

### Channels and promotion

Select `local` by default. The opt-in `public-index` setting requires
`PublicRelease=true` and no explicit build metadata. It rejects a non-public
input even if dropping its commit could make it uploadable. This avoids the
candidate's equal-height branch collision from erasing commit identity.
No separate official setting is needed. The
[release caller](../../../../../private/app/workflow-delivery/docs/integration/python.md#concrete-python-release-integration)
retains its own eligibility, commit and approval checks. The library cannot
authorize an upload. There is no release-only rewriting or override.

For non-public local builds, append `.devK` to the admitted base before the
local segment. The following examples assume prefix `g` and version ID `0481029`.

| Height placement | Public version | Non-public version      |
| ---------------- | -------------- | ----------------------- |
| Build at 7       | `1.2.7`        | `1.2.7.dev0+g0481029`   |
| Prerelease at 7  | `1.2.3b7`      | `1.2.3b7.dev0+g0481029` |
| Revision at 7    | `1.2.3`        | `1.2.3.dev7+g0481029`   |
| Fixed, no height | `1.2.3`        | `1.2.3.dev0+g0481029`   |
| Development at 7 | `1.2.3.dev7`   | Reject                  |

Use the effective Revision height for K when absent from the three-component
core, otherwise zero. Each admitted non-public version sorts below its public
counterpart. For a fixed recipe with increasing Build or prerelease height,
the later non-public version exceeds the earlier public version. For Revision,
only non-public versions advance with height. Do not infer chronology from
hash order or promise unique numbers for equal heights.

A base already using `.devN` has no lower slot with the same number. Reject
non-public builds of that recipe. In the implementing change, migrate the
[demo](../../../../../sample/nbgv-hatch-demo/version.json) to
`1.2.3-alpha.{height}` and update its examples together. Keep the
[Bridge](../../../../app/dev-credential-bridge/version.json) and
[smoke fixture](../../../../../../tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-python/version.json)
on their numbered beta recipes. Exercise both public and non-public contexts
without changing release eligibility.

## Integration boundaries for the remaining workstreams

- **B, metadata and templates.** The selected input, canonical version and
  metadata remain distinct. A selector that loses a prerelease or cannot
  establish its provenance must fail for that use. Resolve the supported
  selector matrix, NuGet precision and padding, and explicit Python input
  dispatch in [#2396](https://github.com/hcoona/three/issues/2396). Bind
  synthetic fields after aliases, keeping raw keys available
  ([#2393](https://github.com/hcoona/three/issues/2393)). Preserve JSON types
  and derive normalized NBGV prerelease tuples from the source prerelease.
  Derive PEP 440 tuples from packaging, including epoch display options
  ([#2397](https://github.com/hcoona/three/issues/2397)). Test the values
  imported from generated modules.
- **C, Hatch lifecycle.** Keep metadata evaluation independent of artifact
  generation. Target read-only queries and an explicit build hook for file
  generation. Direct and Git-free sdist builds must agree on version and
  included files. Respect Hatchling's root `PKG-INFO` boundary even inside an
  unrelated repository. Avoid shadowing editable source with a site copy.
  [#2398](https://github.com/hcoona/three/issues/2398) owns legacy `write`
  migration, artifact inclusion and reinstall guidance. Coordinate configuration
  and the [passive reader](../../../../../private/app/workflow-delivery/Native/Python/passive.py)
  in the same change. Preserve current file generation until that migration.
- **D, command execution.** Resolve explicit configuration, environment and
  automatic discovery in that order. Separate the executable's resolution
  base, subprocess directory and absolute project argument. An external
  target may supply a different SDK or tool manifest. Keep caller-relative
  behavior until [#2399](https://github.com/hcoona/three/issues/2399) settles
  the trust boundary and migration for target-relative execution. Verify
  tool identity as well as successful output. Retain explicit forwarding
  directory semantics and distinguish missing, unusable and failed tools.
- **E, integration.** [#2041](https://github.com/hcoona/three/issues/2041)
  exercises the installed candidate through Hatch and the console entry
  point, including a wheel rebuilt from the sdist. Check import origin,
  actual version and archive metadata. Verify the three consumers above
  and keep the library's own static Hatchling version independent. Supply
  one migration guide and release notes. Release Plan 3 owns subsequent
  publication decisions.

## Model and implementation evidence

[VersionProjectionV3](models/VersionProjectionV3.tla) uses the shared
[finite ordering and producer primitives](models/NbgvPep440Rules.tla).
The legacy `TargetProject`, channel experiments and its more permissive
compound development grammar remain candidate research. The selected model
operates on tokenized inputs. It samples valid and invalid configurations,
checks exact admission, compares every admitted phase pair in each sampled
vocabulary, and checks prerelease polarity, channels, promotion, height
and version-commit preservation.

Run from the repository root with the [locked tools](../../../../../../docs/engineering/workspaces.md#tla).

```sh
models=src/public/lib/nbgv-python/docs/design/models
python eng/scripts/tla.py sany "$models"/*.tla
python eng/scripts/tla.py tlc -workers 2 -config "$models/VersionProjectionV3.cfg" "$models/VersionProjectionV3.tla"
```

TLC 2.19 checked 3,216 distinct states with no errors in the
[positive configuration](models/VersionProjectionV3.cfg). The state families
are independent samples. TLC explores each family separately.

| Family     | Boundary                                                                                                                                                |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Vocabulary | 26 resolved profiles including both implicit-zero settings, 64 token sequences per profile, numbers 0, 1, 2, 9 and 10                                   |
| Build      | Three core shapes, five recipes, heights 0 through 2, offsets -2 through 1 within the producer domain, both public flags, metadata choices and channels |
| Identity   | Two checkout IDs, seven version identifiers, two prefixes, with and without a base prerelease or metadata                                               |

Replace the config in the TLC command with each of the following files.
Each run returned exit 12 on the named invariant. A parser error, a different
invariant or an incomplete run supplies no such evidence.

| Deliberately false alternative                                                           | Expected violation               |
| ---------------------------------------------------------------------------------------- | -------------------------------- |
| [Accept the post-release reading first](models/PepFirstCounterexample.cfg)               | `PepFirstPreservesPolarity`      |
| [Keep the old phase as an alias](models/AliasCoexistenceCounterexample.cfg)              | `AliasCoexistencePreservesOrder` |
| [Derive the version suffix from the checkout](models/CheckoutIdentityCounterexample.cfg) | `CheckoutIdentifiesVersion`      |

Each state exposes `example` and `outcome` for later oracle comparison. A's
implementation tests should consume TLC results from the locked model,
compare rejection or canonical components with the production projection
and check observed ordering via packaging. Include controls for each
shortcut above. Exercise the actual CLI and installed Hatch plugin separately
for string parsing, field presence, configuration defaults and file behavior.
The finite checks do not establish Python conformance, general Git semantics,
arbitrary text parsing, all possible metadata or successful publication.
