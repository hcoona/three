# nbgv-python 3.0 design

This is the target for the [3.0 migration](https://github.com/hcoona/three/issues/2400).
The [package README](../../library/README.md) and [Hatch integration](../02-architecture/hatch-integration.md)
describe the implementation. Work package A implements the version projection and
configuration described below.
The [candidate models](semantic-model.md) retain alternatives and failure cases.
This design selects [A's projection](#a-version-projection-contract),
[B's metadata and templates](#b-metadata-and-templates),
[C's Hatch lifecycle](#c-hatch-build-lifecycle) and
[D's command execution](#d-command-execution). It sets the
[integration boundaries](#integration-boundaries-for-the-remaining-workstreams)
for E.
The [local checks](#local-design-checks-for-c-and-d) distinguish the 2.x
baseline and the candidate models from the proposed 3.0 behavior.

## One path to the package version

A package author needs the wheel, sdist and generated Python version to agree.
An API caller investigating a build also needs the original NBGV payload.
Keep these journeys separate at the normalization boundary.

1. The runner executes NBGV once per source evaluation. A trusted
   [unpacked sdist](#where-the-version-and-file-come-from) bypasses this
   source path entirely. NBGV owns Git history, path filtering, height
   and field values. Keep raw JSON, aliases, the full
   checkout `GitCommitId` and `PublicRelease` available through the existing
   mapping. Forwarding and raw retrieval do not apply Python package policy.
2. Resolve the checked-in Hatch settings and select the raw field. Validate
   the source facts needed by that field. Use one shared projection for
   `SemVer2` (the default), its aliases and `NpmPackageVersion`. B owns
   [admission of other selectors](#selecting-a-package-version). Never
   silently switch fields after a rejection.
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

The repository [CLI pin](../../../../.config/dotnet-tools.json) for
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
[release caller](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/app/workflow-delivery/docs/integration/python.md#concrete-python-release-integration)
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
[demo](../../samples/nbgv-hatch-demo/version.json) to
`1.2.3-alpha.{height}` and update its examples together. Keep the
[Bridge](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/public/app/dev-credential-bridge/version.json) and
[smoke fixture](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-python/version.json)
on their numbered beta recipes. Exercise both public and non-public contexts
without changing release eligibility.

## B. Metadata and templates

B defines the values available to Hatch and templates on the source path.
[C](#c-hatch-build-lifecycle) owns
file generation and the separate archive path. Never require B source facts
when consuming an unpacked sdist.

### Selecting a package version

[#2396](https://github.com/hcoona/three/issues/2396) is a **major change**.
A different spelling of a field must never opt out of A's checks. Use the
original JSON keys for source facts. Resolve the configured name once, after
trimming surrounding whitespace. Accept ASCII case variants of the names
below and their snake_case aliases, including hyphens in place of underscores.
For example, `npm-package-version` selects `NpmPackageVersion` and `version`
selects the raw .NET `Version`. Reject ambiguous payload keys for a consumed
name, including a second key that shadows its alias. Keep the raw API usable
even when a payload cannot identify a package.

Validate the selected nonempty string and require the same payload's
`SemVer2` as a consistency check. Always apply [A](#a-version-projection-contract)
to the reference, including channel, height, commit, metadata and epoch.
A failed check ends the evaluation. Never substitute the reference for a
missing or conflicting selection. A **clean final** below requires
`PublicRelease=true`, an empty source prerelease and an empty `BuildMetadata`
array. Equality of input strings means exact text before normalization.

| Hatch selector and alias                                                     | Admission and result                                                                                                                                                            |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SemVer2` (`semver2`)                                                        | Default. Use A's result.                                                                                                                                                        |
| `NpmPackageVersion` (`npm_package_version`)                                  | Require equality with `SemVer2`. Use the same projection and profile.                                                                                                           |
| `NuGetPackageVersion` (`nuget_package_version`)                              | Require NuGet SemVer 2, Build precision and equality with `SemVer2`. Use A with its default vocabulary.                                                                         |
| `SimpleVersion` (`simple_version`)                                           | Clean final only. Require the exact three-component `SemVer2` core.                                                                                                             |
| `Version` (`version`)                                                        | Clean final only. Keep all four numeric components for Revision height or a fixed four-part version. Require the same first three components and the reported fourth component. |
| `SemVer1`, `AssemblyInformationalVersion`, all other fields and custom names | Reject as package selectors on both public and non-public builds. Keep their values available as metadata.                                                                      |

For example, a public `1.2.3` recipe at Revision height 7 gives
`SimpleVersion=1.2.3` and `Version=1.2.3.7`. Selecting `Version` deliberately
makes that revision part of the Python release. At Build height the fourth
component can encode commit bits, so reject that selection. A two-part
`1.2-beta.{height}` can yield `Version=1.2` and `SimpleVersion=1.2`. Neither
can represent `1.2.0b1`. Use `SemVer2` for projects that build both public and
non-public packages. Compare existing index versions before switching,
especially when leaving a four-part release line.

The [producer](https://github.com/dotnet/Nerdbank.GitVersioning/blob/8ee7630ec8bfe2ac90d411dd5991b1f95ac972f5/src/NerdBank.GitVersioning/VersionOracle.cs#L495-L601)
exposes NPM as SemVer2 and gives NuGet separate formatting options. Read
`VersionOptions.NuGetPackageVersion.SemVer` as the JSON number 2 (including
`2.0`) and `Precision` as the integer 2 or an absent key. Reject null, strings,
booleans, missing SemVer and other modes even if a final happens to match.
Major or Minor precision can erase release numbers. Revision can introduce
a fourth component, including padding or commit bits. SemVer 1 can flatten
and pad prereleases and omit explicit metadata. The standalone SemVer 1 field
also omits the non-public commit prefix. The assembly informational version
can include an unprefixed commit before explicit metadata even on public
builds. Numeric commit text there loses leading zeroes in a PEP 440 local
segment. B declines the [candidate](semantic-model.md)
conversions for those formats. Keep the .NET settings and select `SemVer2`
in Hatch instead. Only `SemVer2` and NPM accept A's `prerelease` table.

### Required facts and failures

- Require the boolean `VersionFileFound=true`, a boolean `PublicRelease`,
  a string `PrereleaseVersionNoLeadingHyphen` and the ordered array of
  nonempty strings `BuildMetadata`. Join entries with dots before comparing
  with the explicit suffix. Entries may contain internal dots. Keep A's
  version-commit token first on non-public builds. For these builds only,
  missing or null `VersionOptions.GitCommitIdPrefix` means `g`. Reject empty,
  nonalphabetic, non-ASCII or mismatched prefixes.
- Require `VersionOptions.Version.VersionHeightPosition` explicitly, even
  when null. Accept only Build (2), Revision (3), Prerelease (4) or null.
  Require integer `VersionHeight >= 0` and integer `VersionHeightOffset`.
  For Build and Revision use zero when height is zero, otherwise their sum.
  For Prerelease check the sum even at zero height. Reject a negative used
  result, including -1. Ignore the offset for fixed versions. Trust NBGV's
  evaluated prerelease and A's agreement check without parsing the recipe.
- Require nonnegative integer `VersionMajor`, `VersionMinor` and `BuildNumber`
  matching the reference core. For Build require `BuildNumber` to equal the
  effective height. For the `Version` selector require a nonnegative integer
  `VersionRevision` matching the fourth component and, for Revision, the
  effective height. Use canonical decimal components without leading zeroes.
  Booleans are never integers here. Other metadata is optional until consumed.
- Omitted or zero numeric epoch gives exactly the same Hatch and template
  text without `0!`. Apply a positive epoch once to the selected release.
  Keep the existing [configuration parser](../../library/src/nbgv_python/config.py)
  for numeric epoch input. Tuple epoch display is independent.
- Reject unsupported settings as configuration errors. Report absent,
  ill-typed or contradictory packaging facts through the typed normalization
  error and chained Hatch error. Name the selected field, offending fact and
  remedy. Report missing tuple fields and invalid literal values with field
  context. Fail before creating or replacing a file. Preserve command and
  malformed JSON diagnostics. A successful CLI exit alone is insufficient.

### String helpers and template bindings

For `normalize_version_field`, require string input and an explicit grammar.
Keep A's standalone public grammar for SemVer2 and NPM names and aliases.
Reserve `field="pep440"` for an explicitly Python input, delegated directly
to [packaging](https://github.com/pypa/packaging/blob/26.3/src/packaging/version.py).
This is the only route here where `1.2.3-1` can mean a post-release.
Reject other dispatch names, including `template` and payload-dependent
selectors. Migrate the [demo helper](../../samples/nbgv-hatch-demo/pyproject.toml)
to `pep440` with this change. Callers with NBGV context should use Hatch.

For standalone `build_template_fields`, keep the exact raw `version`. When
`normalized_version` is supplied, validate and canonicalize it as explicit
PEP 440 input. When omitted, require a public SemVer2 input with the default
profile. An empty string is invalid. Hatch always supplies the projected
version and uses the resolved profile for source prerelease formatting.
Standalone tuple normalization uses the default profile.

[#2393](https://github.com/hcoona/three/issues/2393) is a **minor correction**
relative to 2.x. Preserve A's binding order. Build the metadata view with
aliases and original keys, then bind the three synthetic names in a separate
template mapping. Keep the full `GitCommitId` and boolean `PublicRelease`
when present for [Workflow Delivery](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/app/workflow-delivery/Native/Python/packages.py).
The metadata alias `version` still means `Version`, including in a tuple field
list. Templates use `{Version}` for that value, `{version}` for the exact
selection, `{normalized_version}` for Hatch's canonical result and
`{version_tuple}` for a Python literal. Default text and extensionless output
use the selection. Default Python output uses the canonical version.

### Tuple contracts

[#2397](https://github.com/hcoona/three/issues/2397) is a **major change**.
Retain both modes, the [existing defaults](../../library/README.md#template-fields)
and each option's current mode scope. Changing tuple settings must leave
the package version and metadata unchanged.

- **NBGV** reads the requested metadata keys or unambiguous aliases in order,
  preserving duplicates. Missing keys fail. Skip top-level null and empty
  strings only. Preserve JSON types recursively, including booleans, finite
  floats, arrays as lists and objects as dictionaries with string keys.
  Preserve nested null as `None`. Reject nonfinite numbers and unsupported
  values. The leading-zero string `"0481029"` stays a string. Consumers
  needing a number must convert explicitly.
- With `normalized-prerelease=true`, convert only requested occurrences of
  `PrereleaseVersionNoLeadingHyphen` or its alias. Apply A's source decoder.
  Emit one string such as `"b1"` for `beta.1`, `"dev2"` for `dev.2` or
  `"b2"` for a configured `preview.2`. A bare phase follows the same
  implicit-zero policy. An absent phase adds nothing. Never copy a promotion
  suffix such as `.dev7` from the package. Reject compound or unsupported
  inputs when normalizing. A standalone raw tuple can retain
  `"beta.1.dev.2"`. This does not expand Hatch's grammar.
- **PEP 440** reads the canonical Python version. Emit the integer epoch
  when positive by default, always with `epoch=true`, never with
  `epoch=false`. Append every integer in `Version.release` including trailing
  zeroes, then the optional phase string, `"post", N`, `"dev", N` and
  `"+", local` in that order when present. The last element is one canonical
  string. For example, `2!1.2.0b1.dev0+g0481029.007` yields
  `(2, 1, 2, 0, "b1", "dev", 0, "+", "g0481029.7")`. Explicit Python inputs
  can include post-releases. Tuple display can suppress an epoch, so keep
  the canonical version for comparison.
- Emit self-contained Python literals. Respect `double-quote` and escape
  quotes, backslashes and control characters without changing imported
  values. Use `()` for no elements and a trailing comma for a singleton.
  This guarantee covers generated tuple expressions. Authors remain
  responsible for quoting other substitutions in custom templates.

## Integration boundaries for the remaining workstreams

- **E, integration.** [#2041](https://github.com/hcoona/three/issues/2041)
  exercises the installed candidate through Hatch and the console entry
  point, including a wheel rebuilt from the sdist. Check import origin,
  actual version and archive metadata. Verify the three consumers above
  and keep the library's own static Hatchling version independent. Supply
  one migration guide and release notes. Release Plan 3 owns subsequent
  publication decisions.

## Model and implementation evidence

### A. Projection checks

[VersionProjectionV3](../../specs/VersionProjectionV3.tla) uses the shared
[finite ordering and producer primitives](../../specs/NbgvPep440Rules.tla).
The legacy `TargetProject`, channel experiments and its more permissive
compound development grammar remain candidate research. The selected model
operates on tokenized inputs. It samples valid and invalid configurations,
checks exact admission, compares every admitted phase pair in each sampled
vocabulary, and checks prerelease polarity, channels, promotion, height
and version-commit preservation.

Run from the repository root with the [locked tools](../../../../repo/verification/README.md#run-from-the-repository-root).

```sh
mise exec -- uv run --locked pytest -m tlc scopes/nbgv-python/tests -k VersionProjectionV3
```

TLC 2.19 checked 3,216 distinct states with no errors in the
[positive configuration](../../verification/VersionProjectionV3.cfg). The state families
are independent samples. TLC explores each family separately.

| Family     | Boundary                                                                                                                                                |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Vocabulary | 26 resolved profiles including both implicit-zero settings, 64 token sequences per profile, numbers 0, 1, 2, 9 and 10                                   |
| Build      | Three core shapes, five recipes, heights 0 through 2, offsets -2 through 1 within the producer domain, both public flags, metadata choices and channels |
| Identity   | Two checkout IDs, seven version identifiers, two prefixes, with and without a base prerelease or metadata                                               |

The command also exercises these deliberate counterexamples.
Each run returned exit 12 on the named invariant. A parser error, a different
invariant or an incomplete run supplies no such evidence.

| Deliberately false alternative                                                           | Expected violation               |
| ---------------------------------------------------------------------------------------- | -------------------------------- |
| [Accept the post-release reading first](../../verification/PepFirstCounterexample.cfg)               | `PepFirstPreservesPolarity`      |
| [Keep the old phase as an alias](../../verification/AliasCoexistenceCounterexample.cfg)              | `AliasCoexistencePreservesOrder` |
| [Derive the version suffix from the checkout](../../verification/CheckoutIdentityCounterexample.cfg) | `CheckoutIdentifiesVersion`      |

Each state exposes `example` and `outcome` for later oracle comparison. A's
implementation tests should consume TLC results from the locked model,
compare rejection or canonical components with the production projection
and check observed ordering via packaging. Include controls for each
shortcut above. Exercise the actual CLI and installed Hatch plugin separately
for string parsing, field presence, configuration defaults and file behavior.
The finite checks do not establish Python conformance, general Git semantics,
arbitrary text parsing, all possible metadata or successful publication.

### B. Producer examples and validation

In separate, clean, single-commit Git repositories on Linux, the
[3.11.202-beta CLI](https://github.com/hcoona/three/blob/1933b79a1c747066ea272a4b4fc7bc250ec3db9f/.config/dotnet-tools.json)
with .NET SDK 11.0.101 produced the following examples. Commit just the
indicated `version.json` and run from this repository's root, substituting the
temporary repository path and varying the public flag. The table abbreviates
the varying version commit as `HASH`.

```sh
dotnet tool run nbgv get-version --format json --project "$project" --public-release=false --metadata Build.007
```

| Recipe and options                                                                                                                      | Observed result                                                                                                                            |
| --------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `{"version":"1.2.3-beta.1","gitCommitIdPrefix":"u","nuGetPackageVersion":{"semVer":2,"precision":"build"}}`, non-public                 | SemVer2, NPM and NuGet all emitted `1.2.3-beta.1.uHASH+Build.007`. The options reported `SemVer=2.0` and `Precision=2`.                    |
| `{"version":"1.2-beta.{height}","semVer1NumericIdentifierPadding":5,"nuGetPackageVersion":{"semVer":1,"precision":"revision"}}`, public | NuGet emitted `1.2.0.0-beta-00001`, SemVer2 emitted `1.2.0-beta.1+Build.007` and both numeric fields emitted `1.2`.                        |
| `{"version":"1.2.3-beta.1","nuGetPackageVersion":{"semVer":2,"precision":"revision"}}`, non-public                                      | NuGet emitted `1.2.3.1-beta.1.gHASH+Build.007`. Assembly informational text ended in `+HASH.Build.007` on both public and non-public runs. |

Replaying the CLI output for the first recipe through the
[adapter at 1933b79a](https://github.com/hcoona/three/blob/1933b79a1c747066ea272a4b4fc7bc250ec3db9f/src/public/lib/nbgv-python/src/nbgv_python/hatch_plugin.py)
on Python 3.14.10 with Hatchling 1.33.0 and packaging 26.4 gave
`1.2.3b1.dev1+uHASH.build.7` for SemVer2 and `1.2.3b1+build.7.uHASH` for
NuGet. Only the selector changed. B requires the first result for both.
These observations cover this producer and the pre-B adapter only.

[MetadataAndTemplatesV3](../../specs/MetadataAndTemplatesV3.tla) instantiates
A's projection and source decoder. Run the [positive configuration](../../verification/MetadataAndTemplatesV3.cfg)
and the corresponding counterexamples from the repository root.

```sh
mise exec -- uv run --locked pytest -m tlc scopes/nbgv-python/tests -k MetadataAndTemplatesV3
```

TLC 2.19 checked 7,440 distinct states without errors. The selector matrix
has 6,912 cases across 24 name and NuGet mode combinations, three core
shapes, four recipes, public and metadata flags, two channels and three
epoch settings. It uses the default profile, height 2 and offset 0.
Another 241 cases inject faults and 72 exercise height zero with offset -2.
The 15 PEP 440 tuple cases include explicit Python input outside the package
grammar. Of the 200 NBGV tuple cases, 160 use the standalone default profile
with a separately supplied Python version. The other 40 use Hatch with the
bare or preview profile and the corresponding phase from A. For replay,
`flag` represents `PublicRelease`, `short` represents `GitCommitIdShort`
and `number` represents `VersionMajor`. Supply empty and null metadata for
`blank` and `null`, and omit `missing`.

The same command runs these controls. Each returned exit 12 on the
indicated invariant.

| Deliberately false alternative                                                                | Expected violation    |
| --------------------------------------------------------------------------------------------- | --------------------- |
| [Drop a prerelease by selecting the core](../../verification/CoreAloneCounterexample.cfg)                 | `CoreAloneIsSafe`     |
| [Apply metadata aliases last](../../verification/AliasesLastCounterexample.cfg)                           | `AliasesLastIsSafe`   |
| [Coerce a numeric-looking ID to an integer](../../verification/DigitCoercionCounterexample.cfg)           | `DigitCoercionIsSafe` |
| [Read the tuple phase from the selected Python version](../../verification/SelectedPreCounterexample.cfg) | `SelectedPreIsSafe`   |

The model compares tokenized strings and typed elements. It abstracts
missing and ambiguous facts as unavailable and samples scalar metadata.
It cannot establish raw string equality, parser behavior, literal escaping,
arbitrary JSON round trips, file effects or package conformance.

For B implementation, compare locked TLC `example` and `outcome` pairs with
Hatch decisions and imported tuple values and types. Treat missing cases as
incomplete. Include the four deliberate mistakes as negative controls.
Exercise the following separately at the relevant boundaries.

- Repeat representative CLI cases through the installed adapter. Check
  wheel metadata, generated Python, default text and extensionless output,
  template aliases and raw metadata with SemVer2, another selector and
  `Version` itself. Verify the demo helper and the existing Bridge and
  smoke configurations.
- Inject missing, ill-typed and conflicting facts, alias collisions,
  unrecognized prefix, negative effective height and incompatible NuGet
  options. Assert useful errors and an absent or unchanged output file.
  Check that the raw API still exposes diagnostic JSON.
- Import generated tuples with both quote choices, escapes, Unicode,
  nested containers, booleans, nulls, digit strings and singleton fields.
  Compare exact types as well as values. Cover mapped labels, bare zero,
  dev-only and compound inputs, all epoch displays and trailing zeroes.
  Exercise explicit Python parsing separately from SemVer2 rejection.

## C. Hatch build lifecycle

[#2398](https://github.com/hcoona/three/issues/2398) moves file generation
to an explicit [build hook](https://hatch.pypa.io/latest/plugins/build-hook/reference/).
Keep the `nbgv` version source and register the `nbgv` build hook through
`hatch_register_build_hook` on the same Hatch entry point. Keep Hatchling a
build dependency of consumers. The standalone Python API and console script
must still work without Hatchling. Use Hatchling 1.33.0 as the initial
compatibility baseline for the hook. Check the cached source and archive
behavior below before claiming support for other backend versions.

### Opting into one file

This is the destination for the demo's `write` table. Retain its custom
`template` alongside `file` when migrating. Omitting the template here
selects the default Python module.

```toml
[tool.hatch.version]
source = "nbgv"

[tool.hatch.build.hooks.nbgv]
file = "src/nbgv_hatch_demo/_version.py"
```

- Keep `dynamic = ["version"]`, command, projection and `template-fields`
  settings where they are. The global build hook owns `file` (required),
  `template` and `encoding` (UTF-8 by default). Preserve the
  [writer defaults](../../library/README.md#writing-version-files) and final newline.
  [B](#string-helpers-and-template-bindings) supplies the selected raw
  value, canonical value and tuple.
- With no hook, versioning alone is valid. There is no generation, cleanup
  or inclusion guarantee. A pre-existing file can still be selected by the
  user's own build rules. Registration alone cannot activate a hook.
  Disabling hooks bypasses generation even when configured. A disabled hook
  cannot report its own absence.
- Reject the presence of `[tool.hatch.version.nbgv.write]` on source
  evaluation, including an empty table or both spellings together. Point to
  the new table before launching NBGV. An automatic alias would leave projects
  with no registered hook silently shipping an old or missing module.
- Require the global declaration for both wheel and sdist. At hook
  initialization reject missing or blank `file`, invalid options, a static or
  different version source, legacy `write` or any target-specific `nbgv`
  override. This keeps both archives on one file declaration. Use the
  original project declaration to check dynamic versioning, since Hatchling
  can already have filled the field. Plain queries need no hook settings.
  A target on which Hatchling never calls the plugin cannot enforce these
  checks.
- Reserve a literal project-relative output under the Hatch root, independent
  of `working-directory`. Reject absolute paths, parent traversal, symlink
  escapes, non-file destinations and collisions with root `PKG-INFO`,
  `pyproject.toml` or `hatch.toml`. Keep other build inputs separate from
  this dedicated, untracked output. Move external outputs into
  the package tree or use the existing explicit Python writer separately.
  Project configuration and templates are trusted build inputs.

### Where the version and file come from

Select the tree by the regular file `<Hatch root>/PKG-INFO`. This matches
[Hatchling's dynamic metadata resolution][hatch-core]. Neither a local
`.git` check nor a search for an ancestor repository distinguishes a
monorepo member from an sdist unpacked under someone else's checkout.

| Operation                              | Source tree without root `PKG-INFO`                                           | Unpacked sdist with root `PKG-INFO`                       |
| -------------------------------------- | ----------------------------------------------------------------------------- | --------------------------------------------------------- |
| Plain version or metadata query        | Evaluate A/B through D. Leave absent and existing files untouched.            | Use the archived version without discovery or generation. |
| Wheel or editable metadata preparation | Same read-only evaluation. The backend writes its requested metadata.         | Use archived metadata even if the file is missing.        |
| Standard wheel                         | Refresh the file and include it at its wheel path.                            | Require and include the archived file unchanged.          |
| Standard sdist                         | Refresh the file, preserve its source path and let Hatchling emit `PKG-INFO`. | Repacking is unsupported. The enabled hook rejects it.    |
| Editable wheel                         | Refresh the working-tree file and expose it through the source path.          | Require the existing file and expose the unpacked source. |

File actions in the table require the enabled hook. For a source build,
[Hatchling validates metadata before initializing hooks][hatch-builder].
Keep the evaluation that supplied `metadata.version` on that builder's
[version source instance][hatch-source]. In `initialize`, use its template
fields only if the canonical version matches the builder's version. Fail on
missing or inconsistent state. Scope that result to the builder and start
a fresh evaluation for a new build request. A second invocation during
generation could change the checkout ID without changing the projected
version. Never recover from disk, a global cache or a second CLI call.
The hook's `version` argument is the build mode
(`standard` or `editable`).

Validate the path, inclusion rules and rendering before replacing the output.
Create missing parents on a source build only. Replace the complete encoded
file atomically, clean up any owned temporary file on error and propagate a
build failure. No fallback to previous bytes. Leave a successful write in
place even if packaging subsequently fails. Initialization also runs in
hooks-only mode. Clean and finalize do not refresh or delete the file.
Use separate trees for concurrent builds with different inputs. Atomic
replacement alone cannot keep a second build from changing what gets packed.

On the archive path, Hatchling can bypass the version source entirely.
[Direct version queries][hatch-query] can still call it. In that case use
[Hatchling's core metadata reader][hatch-spec] and packaging to return the
canonical version alone. Do not reapply an epoch or invent template fields,
commit or public-release facts. Reject malformed metadata without falling
back to Git. The active wheel hook must fail if the configured file is
absent or unreadable even when the version source never ran. Build a new
sdist from source. [Hatchling writes its own metadata][hatch-sdist] and
can also include the existing `PKG-INFO` when repacking. A legacy sdist with no
hook can bypass both plugins. Rebuild it from migrated sources to obtain
these checks.

`PKG-INFO` supplies a version. It cannot authenticate the archive or verify
the rendered bytes of a custom template. A stray valid copy in a checkout
masks Git, and a substituted file can disagree with it. Use clean source
roots and trusted, intact archives.
Without that marker a leftover module in a Git-free snapshot cannot rescue
failed NBGV evaluation. Without the marker under an unrelated repository,
the plugin cannot tell which checkout was intended.

### Inclusion and editable installs

For standard builds add the file to the hook's `force_include` map with
its project-relative path as destination. This reaches ignored files even
when selection skips their directory. Let [Hatchling apply its source
mapping once][hatch-paths]. The demo ships
`src/nbgv_hatch_demo/_version.py` beneath the sdist root and
`nbgv_hatch_demo/_version.py` in each standard wheel. Reject an sdist rewrite that
would break lookup after extraction. Require one member per destination.

For editable builds add only an exact, escaped `artifacts` pattern. The
project must expose the package through its editable source mapping. Never
force a site copy. [Hatchling's editable builder][hatch-editable] uses
`force_include_editable` when nonempty and otherwise falls back to ordinary
forced inclusions. An empty override cannot suppress them.

Keep the generated path under one owner. Check static and earlier hook maps
for a forced source covering the file or a destination covering its mapped
path, including directory entries. Reject conflicts before writing, including
explicit editable copies. Leave unrelated entries alone. Run `nbgv` last
among hooks contributing file mappings. Later changes to the output or maps
are unsupported. Remove redundant forces when migrating. A site copy can
shadow a top-level or namespace module or leave an orphan under a regular
package.

An editable install at revision 1 records version 1. Moving to revision 2
alone updates neither the file nor the installed metadata. A new source
build can then write version 2 while the installed metadata remains at 1.
Reinstall editable and start a fresh interpreter to realign them. A stale
site copy after installation is a separate inclusion defect.

### Coordinated migration and acceptance

For external consumers, constrain the build requirement to 2.x while
using legacy `write`. Switch to `nbgv-python>=3,<4` and the new hook in
the same migration. Ensure the build environment has the supported
Hatchling version. A 2.x plugin cannot provide the new hook.

Keep 2.x generation until the implementing change updates the plugin,
[demo configuration](../../samples/nbgv-hatch-demo/pyproject.toml),
[quickstart](../../samples/nbgv-hatch-demo/README.md), package
guidance and [passive reader](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/app/workflow-delivery/Native/Python/passive.py)
together. Remove the demo's redundant static artifact entry. Teach users
to build or install editable to generate the module. Preserve A's recipe
migration. The [Bridge](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/public/app/dev-credential-bridge/python/pyproject.toml)
and [smoke fixture](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-python/pyproject.toml)
need versioning alone.

Share configuration parsing with passive extraction. Keep its existing
`working_directory` from the version settings and `generated_file` from the
global hook, including an absent output, or null without a hook. Reject
ambiguous settings. Never load a backend, discover a command, inspect Git
or write a file to compute these coordinates. Preserve
[project-scoped input ownership](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/app/workflow-delivery/docs/integration/python.md#native-python-ci-group)
and sanitized errors. The [active reader](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/app/workflow-delivery/Native/Python/packages.py)
still requires actual checkout and public-release facts for dynamic source
qualification. An archived version alone cannot satisfy it.

For the installed 3.0 plugin, exercise every row above from a root and a
monorepo member. Compare prepared and built metadata for the same inputs
under [PEP 517](https://peps.python.org/pep-0517/#build-wheel) and
[PEP 660](https://peps.python.org/pep-0660/#build-editable). The
[backend][hatch-pep] can omit preparation under pip and ignores the supplied
metadata directory during a build. Distinguish a frontend's fallback full
build from a metadata-only call. Keep source, ref, tools and settings stable
between calls. Restart preparation after changes.

Compare the package version and generated file's count and bytes across
the direct wheel, sdist and wheels rebuilt with NBGV unavailable, both
outside Git and under unrelated Git. Inspect
the installed module's origin, version and B fields so the demo's fallback
cannot hide omissions. Check ignored and untraversed paths, missing and
stale files, legacy and disabled hooks, failed rendering and a conflicting
force. Inspect editable wheel contents and fresh imports for regular,
top-level and namespace layouts before and after refresh and reinstall.

## D. Command execution

[#2399](https://github.com/hcoona/three/issues/2399) changes `get_version`
to launch in the target directory. This makes a local tool selected from a
monorepo member independent of where the caller started, given the same
launcher and environment. Keep the [2.x regression test's](../../tests/test_runner.py)
absolute project argument. Replace its inherited-directory expectation in
the implementing change.

### Bind the launcher before selecting the child directory

1. Use an explicit Hatch or API `command`, then `NBGV_PYTHON_COMMAND`,
   then a runnable `nbgv` on the caller's search path, finally a runnable
   `dotnet` with `tool run nbgv`. An empty environment value is absent.
   Reject an invalid selected override. Never retry with a lower-priority
   command after selection, even if the selected tool fails to start.
2. Preserve token parsing and the public `discover_command` helper's role
   in selection. Parsed overrides alone do not establish executability.
   Bind the runner's executable (first token) at construction. Keep the
   resulting absolute launcher and fixed arguments in `runner.command`.
   A later caller directory or environment change cannot reselect that
   launcher path. Use a new runner to repeat discovery. This fixes the
   path only. The child inherits the invocation environment and a shim can
   still dispatch to another program.
3. Keep absolute paths. Anchor path-bearing relative executables, including
   `./nbgv`, as shown below. Resolve bare names against the caller's
   [platform search path](https://docs.python.org/3.14/library/shutil.html#shutil.which)
   before launching, including relative search results. Never add the
   target to the search. Preserve the named launcher path, including shims.
   Reject ambiguous drive-relative paths on Windows. Pass an argument vector
   with an [absolute executable](https://docs.python.org/3.14/library/subprocess.html#subprocess.Popen)
   and no shell. Leave later tokens unchanged. In `python ./wrapper.py`
   the script is an argument interpreted by Python in the child directory.

| Command origin                              | Base for a path-bearing relative executable                   |
| ------------------------------------------- | ------------------------------------------------------------- |
| Hatch `command`                             | Hatch project root, even with a different `working-directory` |
| Direct API `command`                        | Caller directory at runner construction                       |
| Environment override, including under Hatch | Caller directory at runner construction                       |
| Automatic discovery                         | Caller search context at runner construction                  |

Resolve relative operation paths at the time of the call. Use only the
child's `cwd`. Never change the parent process directory.

| Operation                                                               | Child directory                                                                    | Arguments added by the wrapper                                   |
| ----------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Hatch source evaluation                                                 | Absolute `working-directory` resolved from the Hatch root, defaulting to that root | `get-version --format json --project <absolute child directory>` |
| API or runner `get_version`                                             | Absolute `project_dir` resolved from the caller, defaulting to the caller          | Same single absolute project argument and JSON request           |
| Public `forward(project_dir=...)`, runner `forward` or `run` with `cwd` | Specified directory resolved from the caller                                       | None                                                             |
| Forward or run without a directory, including the console script        | Inherit the caller                                                                 | None                                                             |

Forwarding passes through even a user-supplied `get-version --project ...`.
It never interprets the arguments to infer a target, require Git or apply
A/B. Retain streaming for forwarding and capture for typed retrieval.

### Tool identity and migration

A standalone launcher needs no local tool manifest. For
[`dotnet tool run`](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-tool-run)
the child directory determines the in-scope manifest and starts the CLI's
[SDK search](https://learn.microsoft.com/en-us/dotnet/core/tools/global-json).
The same rule applies to an absolute `dotnet` executable, configured tokens,
the environment and automatic fallback. Delegate selection to .NET. Do not
parse manifests, restore tools, install SDKs or retry in the caller's
directory. A manifest can come from an ancestor outside the intended
repository.

Treat the target and its ancestors as trusted execution inputs before
requesting a version. A different repository may select a different
[full-trust tool](https://learn.microsoft.com/en-us/dotnet/core/tools/global-tools).
Pinning the host alone leaves that choice open. Check the effective SDK and
tool version in the target. For a trusted external checkout with no local
tool, use an absolute standalone `nbgv` or provision the intended local tool
there. Use absolute paths for previously caller-relative Hatch launchers
and for script arguments that must stay fixed. A standalone tool still runs
in the target. This API provides no sandbox for untrusted checkouts.

To deliberately use a caller's local tool across repositories, forward the
complete command from that caller with an absolute `--project` and handle
the result there. This preserves the caller's choice for passthrough use.
There is no implicit compatibility fallback for Hatch or typed retrieval.

### Failure boundaries

Select the command first, then validate the operation directory before
launch. An unresolved bare name fails during search. Automatic search
skips non-runnable candidates and can reach the `dotnet` fallback. A
selected explicit path is anchored without requiring it to exist. For a path
with a missing target directory, report the directory problem before
attempting to execute it. Preserve OS causes and distinguish failure to
start a process from an error reported by a running child.

| Condition                                                                  | Python result                                                      | Console result when applicable                      |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------ | --------------------------------------------------- |
| Malformed command                                                          | Configuration `ValueError` or `TypeError`                          | Diagnostic and 2 for malformed environment syntax   |
| No candidate or missing launcher, including an override                    | `NbgvNotFoundError`                                                | Installation or override guidance and 127           |
| Missing, inaccessible or non-directory project or explicit cwd             | `NbgvDirectoryError` under `NbgvError`                             | Console has no directory option                     |
| Selected launcher denied execution, invalid format or other spawn failure  | `NbgvLaunchError` under `NbgvError`                                | Start failure and 126                               |
| Child exits unsuccessfully, including SDK, manifest, restore or Git errors | `NbgvCommandError` with status and captured streams when requested | Preserve child exit status and streamed diagnostics |
| Successful retrieval emits malformed JSON or a non-object                  | `NbgvJsonError` retaining the output                               | Passthrough does no JSON parsing                    |

Name the failing operation, selected origin, launcher and effective directory
when known. For local tool failures suggest checking the target SDK, manifest
and restore state. Do not classify by matching localized stderr. Keep raw
output and argv available to the requesting API where applicable. Avoid
echoing arbitrary arguments, payloads or environment values in wrapper
diagnostics. The child owns its forwarded streams. At the Hatch adapter
raise a plain `RuntimeError` chained from the command or configuration error.
[Hatchling can reconstruct that exception][hatch-source], so the message
must stand on its own.

### Execution checks

Observe the actual executable, child directory, arguments, tool version
and returned project identity. Exercise caller and target at the repo root,
in a member and outside, including two conflicting manifests, no target
manifest and an incompatible SDK. Repeat local-tool selection from all
three origins. Include a decoy relative launcher in the target, different
Hatch root and target, a reused runner after a directory change, both
forwarding modes, an uninstalled tool, absent directory, missing and denied
executables, bad JSON and child failure. Check API errors, Hatch diagnostics
and installed CLI status. Verify the actual Windows search behavior before
claiming parity with POSIX.

## Local design checks for C and D

These observations use an unmodified **2.2.0.dev1** wheel built from
[9744d5e3](https://github.com/hcoona/three/commit/9744d5e36464bee75994d630b22560c1d19aadeb)
and that revision's demo in a temporary detached sparse clone with full
history. The host ran Ubuntu 26.04 x86-64, CPython 3.14.10, Hatchling
1.33.0, packaging 26.4, pyproject-hooks 1.3.3, editables 0.6 and .NET SDK
11.0.101. The library's `src` tree matches the
[2.1.0 release tag](https://github.com/hcoona/three/tree/2cba0705de6388c962a1160161aeb9e03d492c0c/src/public/lib/nbgv-python/src).
These checks explain the migration. They do not qualify 3.0 or establish
the behavior of the published 2.1.0 wheel.

### Hatchling observations

From the demo root, start with the ignored file absent for each operation.
Use `hatchling version` and separate calls to `hatchling.build` through
pyproject-hooks with no pip tracker, no preparation fallback and distinct
output directories. Inspect the archives directly.

| Probe                                                                                                                                    | Observed on 2.x                                                                                                                                                                                                                     |
| ---------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Query, wheel and editable metadata preparation, direct wheel, sdist, editable build                                                      | Each wrote the file. Both prepared `METADATA` files matched the two wheel metadata files byte for byte.                                                                                                                             |
| Direct wheel and sdist                                                                                                                   | Each contained one generated file at the expected path. Both carried version `1.2.3.dev177+gbe2789558d6c15030d17857a22cf7b4b8f85b4db`. This old non-public dev recipe is rejected by A.                                             |
| Extract separately outside Git and under a different Git history. Limit PATH to the venv and point the override at an absent executable. | Both rebuilt wheels retained that version and the direct wheel's module bytes. Wheel metadata preparation under outer Git also succeeded. A direct `hatchling version` outside Git tried the missing executable despite `PKG-INFO`. |
| Remove only the module from a fresh extraction                                                                                           | Wheel build succeeded with the module missing.                                                                                                                                                                                      |
| Keep the module but remove `PKG-INFO` outside Git                                                                                        | Wheel build failed both with a missing launcher and with standalone NBGV reporting no repository.                                                                                                                                   |
| Compare editable wheels before and after adding a wheel `force-include` from the generated source path to itself in the scratch manifest | The first used a source `.pth` with no module copy. The second also carried `nbgv_hatch_demo/_version.py`. This establishes copy presence only. Actual shadowing depends on import layout.                                          |

Rebuilding an sdist from the intact Git-free extraction produced two
members at the same root `PKG-INFO` path. The supported archive journey
ends in a wheel.

To separate editable metadata drift from shadowing, install the ordinary
editable wheel and two scratch variants in separate environments. For both
variants set wheel `dev-mode-dirs` to `["src/nbgv_hatch_demo"]` to expose
the generated file as top-level `_version`. In one variant also force the
file to `_version.py`. Restore the demo manifest, commit a blank line to
the demo README in the clone and build a new sdist. Inspect the installed
version with `uv pip list` and the imported module's version and path with
`python -m pydoc` from outside the source tree.

| Editable install                  | Installed metadata | Fresh import after the build |
| --------------------------------- | ------------------ | ---------------------------- |
| Ordinary demo                     | dev177             | dev178 from source           |
| Top-level module                  | dev177             | dev178 from source           |
| Top-level module with forced copy | dev177             | dev177 from site-packages    |

Rebuilding and reinstalling the ordinary editable wheel brought both
readings to dev178. This probe did not cover namespace packages.

### Command observations

Use the same absolute demo `--project` with
`dotnet tool run nbgv -- get-version --format json`. Check
`dotnet tool run nbgv -- --version` in each working directory. The two
restored manifests returned the same checkout `GitCommitId` but different
version identifiers.

| Working directory                                                                                                                                                 | Tool identity              | SemVer2 suffix prefix |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------- | --------------------- |
| [Current manifest](https://github.com/hcoona/three/blob/9744d5e36464bee75994d630b22560c1d19aadeb/.config/dotnet-tools.json) at repo root                          | `3.11.202-beta+8ee7630ec8` | `gbe27895…`           |
| Child of a separate repository with the [study manifest](https://github.com/hcoona/three/blob/6cd0c7baffe8e5dc220ec46b1a4d65fac4f519c4/.config/dotnet-tools.json) | `3.10.94+dea9a6c17c`       | `g9744d5e…`           |

The demo subdirectory also selected 3.11.202-beta. Forwarding through the
installed console script with the same absolute `dotnet` launcher and
`tool run nbgv` override reproduced both identities. Forwarding `pwd`
reported the caller directory. A relative standalone path valid in the
repo root failed from the demo, where its absolute spelling worked.
Missing and non-executable path overrides surfaced `FileNotFoundError`
and `PermissionError` respectively.

With a separate Git repository lacking a manifest as the absolute project,
the repo-root local tool returned the external checkout ID. The same command from
the external directory exited 1. An absolute standalone 3.11.202-beta
there returned that ID with `VersionFileFound=false`, useful for diagnosis
and insufficient for packaging. A scratch manifest selecting unrestored
3.0.0 and a separate `global.json` requiring unavailable SDK 99.0.100 with
roll-forward disabled produced child exits 1 and 155 respectively. Those
numbers describe this host only.

### Relationship to the candidate models

Replayed the [existing configurations](semantic-model.md#reproducing-the-bounded-model-checks)
with the locked TLC 2.19 command above, two workers and each matching
module. The positive runs completed and each negative run exited 12 for
the stated conjecture.

- [BuildLifecycle](../../specs/BuildLifecycle.tla) visited 60,800 states.
  Adopt read-only evaluation, same-input prepared and archive agreement,
  stale snapshot rejection, explicit activation and editable isolation.
  The model assumes valid archive metadata and abstracts rendered bytes
  as a revision. C rejects empty hook declarations and competing forces
  that the model allows or excludes from its isolation guarantee. The
  model has no sdist repackaging transition.
  [EditableMetadataTracksCommitWithoutReinstall](../../verification/Pep660EditableDriftCounterexample.cfg)
  failed after editable install, commit advance and sdist build with
  `siteCopyVer = 0`. The model's revisions represent version-changing inputs.
- [CommandExecution](../../specs/CommandExecution.tla) visited 7,560 states.
  Adopt mechanism uniformity, anchored launch and target-directory lookup.
  Use the caller as `configRoot` for an explicit API command. Monorepo
  success assumes a runnable tool, usable SDK and restored manifest where
  needed. [CrossRepoWithoutTargetManifestSucceeds](../../verification/CrossRepoLocalToolBoundaryCounterexample.cfg)
  failed even with an explicit local-tool command and compatible SDK.
  Its Git predicate describes version retrieval. Arbitrary forwarding can
  succeed outside Git. The model abstracts search, distinct manifest
  versions, platform errors and child diagnostics.

During implementation compare the observed decisions and artifact contents
with the applicable laws. Keep the two counterexamples as limits. Exercise
concrete paths, cache sharing, imports and OS diagnostics separately.

[hatch-core]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/metadata/core.py#L83-L111
[hatch-builder]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/builders/plugin/interface.py#L90-L174
[hatch-source]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/metadata/core.py#L1544-L1601
[hatch-query]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/cli/version/__init__.py#L42-L55
[hatch-spec]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/metadata/spec.py#L72-L92
[hatch-sdist]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/builders/sdist.py#L169-L196
[hatch-paths]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/builders/plugin/interface.py#L217-L248
[hatch-editable]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/builders/wheel.py#L875-L889
[hatch-pep]: https://github.com/pypa/hatch/blob/c93b5427189f68a1f113b7f282b5ad11cecf00f0/backend/src/hatchling/build.py#L50-L143
