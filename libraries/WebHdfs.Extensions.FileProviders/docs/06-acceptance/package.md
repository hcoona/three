# WebHdfs.Extensions.FileProviders acceptance

## WEBHDFS-001

A consumer must resolve the provider without a cluster. Under a controlled transport the provider must distinguish a file, a directory and a missing path. The [provider design](../05-design/provider-semantics.md) describes additional counterexamples.

See the [test guide](../../tests/README.md) for the offline suites, bounded models
and separate live scenarios. A passing default run does not exercise a
cluster.
