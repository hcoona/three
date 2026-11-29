# WebHdfs.Extensions.FileProviders

[![NuGet](https://img.shields.io/nuget/v/WebHdfs.Extensions.FileProviders.svg)](https://www.nuget.org/packages/WebHdfs.Extensions.FileProviders/)

A read-only `Microsoft.Extensions.FileProviders.IFileProvider` implementation for Apache Hadoop HDFS over the WebHDFS REST API.

## Features

- Implements `IFileProvider` (`WebHdfsFileProvider`), `IFileInfo` (`WebHdfsFileInfo`), `IDirectoryContents` (`WebHdfsDirectoryContents`), and `IChangeToken` (`PollingFileChangeToken`)
- Streams file contents directly via WebHDFS `OPEN` and lists directories via `LISTSTATUS`
- Single-path polling change detection (`Watch(string)` / `Watch(string, TimeSpan)`) based on modification timestamps
- Multi-targeting: `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`

## Installation

```shell
dotnet add package WebHdfs.Extensions.FileProviders
```

## Quick Start

```csharp
using System;
using System.IO;
using Microsoft.Extensions.FileProviders;
using WebHdfs.Extensions.FileProviders;

var provider = new WebHdfsFileProvider(
    new Uri("http://namenode:9870"),
    TimeSpan.FromSeconds(10));

// Read a file
IFileInfo fileInfo = provider.GetFileInfo("/data/sample.txt");
if (fileInfo.Exists && !fileInfo.IsDirectory)
{
    using Stream stream = fileInfo.CreateReadStream();
    using var reader = new StreamReader(stream);
    Console.WriteLine(reader.ReadToEnd());
}

// List a directory
IDirectoryContents contents = provider.GetDirectoryContents("/data");
if (contents.Exists)
{
    foreach (IFileInfo entry in contents)
    {
        Console.WriteLine($"{entry.Name} (dir={entry.IsDirectory}, len={entry.Length})");
    }
}
```

### Watching a Single File

`Watch` returns a `PollingFileChangeToken` (`ActiveChangeCallbacks == false`) that checks the exact path's modification timestamp via WebHDFS `GETFILESTATUS` when `HasChanged` is read. Wildcard/glob patterns (`*`) are **not** supported and throw `NotSupportedException`, and `RegisterChangeCallback` is a no-op (`EmptyDisposable.Instance`). Once `HasChanged` returns `true`, the token is one-shot—call `Watch` again to obtain a fresh token:

```csharp
using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Primitives;
using WebHdfs.Extensions.FileProviders;

var provider = new WebHdfsFileProvider(new Uri("http://namenode:9870"));

// Exact path only (passing "*" throws NotSupportedException)
IChangeToken token = provider.Watch("/config/settings.json");
while (!token.HasChanged)
{
    await Task.Delay(TimeSpan.FromSeconds(1));
}

Console.WriteLine("File modified");
```

## Scope & Limitations

- **Read-only**: Only `GETFILESTATUS`, `LISTSTATUS`, and `OPEN` operations are supported.
- **Anonymous HTTP/HTTPS**: Uses anonymous WebHDFS requests (no built-in Kerberos/SPNEGO or custom `HttpClient` constructor overload).
- **Single-path `Watch`**: `Watch(string)` and `Watch(string, TimeSpan)` throw `NotSupportedException` if `filter` contains `*`.
- **Not Native AOT compatible**: `IsAotCompatible` is `false` due to reflection-based `System.Text.Json` serialization of WebHDFS DTOs.

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/WebHdfs.Extensions.FileProviders)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/WebHdfs.Extensions.FileProviders/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
