# One commit pointer per suite

The CLI takes completed Debian archives, not projects to build. APT
readers and the publisher share only the signed repository format.
The [publisher](../../src/Publisher.cs) stages immutable pool and index
objects, then conditionally replaces one signed `InRelease`. It depends
on [Debian tools and GnuPG](../../src/DebianTools.cs) and an
[object store](../../src/R2ObjectStore.cs) with strongly consistent reads
and atomic conditional writes. Its local working directory is disposable.

The public read endpoint may cache past immutable objects. It must not
hide a newly created object behind a cached miss. The upstream workflow
owns credentials, runner choice, artifact transfer and approval. No
deployment service or workflow runs as part of this component's tests.
See [assumptions](../04-contracts/publishing.md#bounds-and-assumptions)
and the [CLI build profile](../../../../repo/build/dotnet/cli/Directory.Build.props).
