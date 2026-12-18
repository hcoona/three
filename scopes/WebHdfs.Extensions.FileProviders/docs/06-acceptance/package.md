# WebHdfs.Extensions.FileProviders acceptance

## WEBHDFS-001

Refines [WEBHDFS-001](../03-requirements/package.md#webhdfs-001) via [GetFileInfo](../../src/WebHdfsFileProvider.cs): project a status response into file metadata without treating a directory or missing entry as an existing file.

TLA+: [CallerRequests](../../specs/PathAndProjectionDecisions.tla) → [TypeSegregationAndMetadataLaw](../../verification/PathAndProjectionDecisions.cfg)

A consumer must resolve the provider without a cluster. Under a controlled transport the provider must distinguish a file, a directory and a missing path. The [provider design](../05-design/provider-semantics.md) describes additional counterexamples.

See the [test guide](../../tests/README.md) for the offline suites, bounded models
and separate live scenarios. A passing default run does not exercise a
cluster.
