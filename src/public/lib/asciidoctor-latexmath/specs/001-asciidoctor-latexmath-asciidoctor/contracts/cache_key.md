# Cache Key and Disk Cache

## Render identity and disk key

FR-011 defines which requests can reuse a render. The render digest is SHA256
of a JSON array with the following fields in order.

1. Content hash under Normalization-E
2. Output format
3. Effective preamble hash
4. Font-size hash
5. PNG PPI, or `-` for other formats
6. Entry type (`block` or `inline`)
7. Selected engine family
8. Effective engine tokens encoded as an array beginning with `argv`

The tokens identify the configured executable and ordered arguments after
normalization, including any explicit executable path. The renderer appends
its generated input file and output directory after forming this identity.
Installed versions, converter identity, timeout, and cache or output locations
are outside this projection. The disk key is the SHA256 of the lines
`latexmath-cache-v2`, the extension version, and the render digest, joined
without a trailing newline.

Automatic stems use FR-010's target digest. The ordered JSON fields are content
hash, preamble hash, font-size hash, entry type, engine family, effective engine
tokens, and target PPI. Default PNG resolution and non-PNG outputs use `-` for
target PPI. The output extension differentiates the formats.

## Lookup and publication

The key identifies a directory containing an artifact and `metadata.json`.
The metadata format remains version 1. It records the key, content and preamble
hashes, format, font size, configured engine command, PPI, entry type, tool
presence, creation time, expected SHA256, and size. The configured command
in metadata is diagnostic. The key uses the normalized configuration.
PNG metadata records an integer PPI from 72 through 600. Other formats record
`null` for PPI. Tool presence maps tool names to booleans.

The renderer holds the per-key lock across lookup and storage. A hit requires
readable metadata with the supported version, expected key and required fields,
and an artifact whose checksum matches. For storage, stage the artifact and
metadata in their destination directory and replace the artifact before the
metadata. A subsequent reader treats incomplete or mismatched pairs as misses.

After a hit, reuse a regular target file with the expected checksum. Replace a
missing target, symbolic link, or mismatched file atomically from the cached artifact. On a miss,
FR-051 requires atomic replacement regardless of the previous target bytes.
FR-010 and FR-040 protect the output paths claimed within one document before
the renderer checks the file on disk.

## Compatibility and verification

Legacy engine-agnostic keys are cold misses under the new disk key. Old cache
entries remain available for explicit cleanup under FR-039. Switching installed
versions without changing the configured invocation can reuse an entry. Use
a separate cache directory or clear the cache when an installed-tool upgrade
requires a fresh render.

The [RSpec cache contract](../../../spec/cache/cache_key_contract_spec.rb) and
[rendering models](../../../docs/architecture/render-models.md) exercise identity,
reuse, and publication.
