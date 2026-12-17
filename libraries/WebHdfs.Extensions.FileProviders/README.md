# WebHdfs.Extensions.FileProviders

[![NuGet](https://img.shields.io/nuget/v/WebHdfs.Extensions.FileProviders.svg)](https://www.nuget.org/packages/WebHdfs.Extensions.FileProviders/)

A read-only `Microsoft.Extensions.FileProviders.IFileProvider` for Apache Hadoop
WebHDFS and HttpFS. It supports .NET Standard 2.0 and 2.1, .NET Framework 4.6.2,
.NET 10, and .NET 11. The modern .NET targets use source-generated JSON for
Native AOT compatibility.

## Installation

The examples below use the 2.0 contract. To install 2.0.0 once it is available
on your feed, run:

```shell
dotnet add package WebHdfs.Extensions.FileProviders --version 2.0.0
```

## Mounting and reading

Set the HDFS mount root separately from the HTTP endpoint. Include any
gateway prefix in the base URI, up to the path preceding `/webhdfs/v1`.
Constructors without a root argument mount `/`.

```csharp
using System;
using System.IO;
using Microsoft.Extensions.FileProviders;
using WebHdfs.Extensions.FileProviders;

using var provider = new WebHdfsFileProvider(
    new Uri("https://gateway.example/hadoop"),
    root: "/app",
    defaultPollingInterval: TimeSpan.FromSeconds(5));

IFileInfo file = provider.GetFileInfo("/data/sample.txt");
if (file.Exists)
{
    using Stream stream = file.CreateReadStream();
    using var reader = new StreamReader(stream);
    Console.WriteLine(reader.ReadToEnd());
}

IDirectoryContents directory = provider.GetDirectoryContents("/data");
if (directory.Exists)
{
    foreach (IFileInfo entry in directory)
    {
        Console.WriteLine(entry.Name);
    }
}
```

Inputs are relative to the mount, including paths with a leading slash.
The provider accepts both slash styles as input separators and rejects traversal
above the mount locally. Use `GetFileInfo` for regular files and
`GetDirectoryContents` for directories. The latter materializes one `LISTSTATUS`
response and exposes file and directory children. If a listed file name contains
a literal backslash, open the listed `IFileInfo` directly. Wire-visible symlinks
are excluded. On HttpFS deployments that resolve symlinks on the server, the
backend controls the effective boundary of that traversal.

Missing paths, the wrong target kind, and recognized Hadoop file-ancestor or
unresolved-symlink responses map to absent values. HTTP faults such as permission
denial and standby surface as exceptions, as do malformed successful responses.

Metadata stays readable and a directory listing stays enumerable after
provider disposal. Open a stream before disposing the provider. An open reads
the live path, so its length can differ from the captured metadata. Dispose
each stream to release its response. With the default client, an `OPEN` can
follow one valid WebHDFS 307 redirect. HTTPS-to-HTTP redirects fail closed. A
caller-supplied client or handler owns its redirect and credential-forwarding
policy. The provider requires a final HTTP 200 response for a stream.

## Watching for changes

`Watch` accepts an exact file or directory path, or a case-sensitive
single-directory glob such as `config/*.json`. Both `*` and `*.*` match names
without an extension. A poll makes one metadata request. It compares inode
identity when provided, length, modification time, and kind. A glob compares
the set of matching direct files.

```csharp
using Microsoft.Extensions.Primitives;

using var registration = ChangeToken.OnChange(
    () => provider.Watch("config/*.json"),
    () => Console.WriteLine("A matching file changed"));
```

A token latches once, before its callbacks run. Call `Watch` again for a new
token when using `HasChanged` directly. A failed initial observation latches on
the first successful poll. A failure after a valid observation keeps the
original baseline until polling recovers. Recursive globs, wildcards in a
directory segment, traversal in glob patterns, and a nonpositive interval yield
`NullChangeToken`. Disposing the provider stops polling.

## Migrating from 1.x

- Acquire `IFileInfo` and `IDirectoryContents` through the provider. To refresh
  metadata, get a new value. Dispose the provider, each opened stream, and each
  callback registration according to their lifetimes.
- Use `GetDirectoryContents` to check for a directory. A directory name passed
  to `GetFileInfo` yields an absent file with `Length == -1`. A directory entry
  obtained from a listing has `IsDirectory == true` and `Length == -1`.
- Use provider-relative paths. `WebHdfsFileInfo.RelativePath` is normalized and
  omits the leading separator. Use the root argument to set the HDFS mount.
- Use a new positive interval to create another active watch. The provider's
  default is five seconds. Existing watches retain their configured interval.

See the [provider semantics](docs/05-design/provider-semantics.md) for the HTTP
and polling boundaries and the [changelog](CHANGELOG.md) for version history.

## Verification

See the [test guide](tests/README.md) for the offline suites, bounded models
and separate live scenarios. A passing default run does not exercise a
cluster.

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
