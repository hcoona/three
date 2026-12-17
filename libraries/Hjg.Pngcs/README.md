# Hjg.Pngcs (`IO.Github.Hcoona.Pngcs`)

[![NuGet](https://img.shields.io/nuget/v/IO.Github.Hcoona.Pngcs.svg)](https://www.nuget.org/packages/IO.Github.Hcoona.Pngcs/)

A progressive, line-oriented PNG reader and writer library for .NET, originally ported from Java's PngJ by Hernán J. González. Designed to stream large non-interlaced PNG images row by row without loading the entire bitmap into memory.

## Features

- **Streaming row-by-row I/O**: Read and write non-interlaced PNG scanlines sequentially with minimal memory footprint via `PngReader` and `PngWriter` (reading Adam7 interlaced PNGs buffers the decoded image via `PngDeinterlacer`)
- **All PNG color models and bit depths**:
    - `RGB8` / `RGB16` / `RGBA8` / `RGBA16`
    - Grayscale `G16` / `G8` / `G4` / `G2` / `G1` and Grayscale+Alpha `GA16` / `GA8`
    - Indexed palette `PAL8` / `PAL4` / `PAL2` / `PAL1`
- **Interlaced PNG reading**: `PngReader` supports reading Adam7 interlaced PNGs via `PngDeinterlacer` (writing interlaced PNGs is not supported)
- **Metadata chunks**: Read and write standard and custom PNG chunks (`tEXt`, `zTXt`, `iTXt`, `pHYs`, `tIME`, `PLTE`, `tRNS`, `gAMA`, `cHRM`, `iCCP`, etc.) via `PngMetadata`
- **Modern .NET & Native AOT**: Multi-targets `netstandard2.0`, `netstandard2.1`, `net10.0`, and `net11.0` with `IsAotCompatible=true`

## Installation

```shell
dotnet add package IO.Github.Hcoona.Pngcs
```

## Quick Start

### Progressive Row-by-Row Reading

```csharp
using Hjg.Pngcs;

using PngReader reader = FileHelper.CreatePngReader("input.png");
reader.SetUnpackedMode(true); // Unpack 1/2/4-bit samples so Scanline length == SamplesPerRow
ImageInfo info = reader.ImgInfo;
Console.WriteLine($"Image: {info.Cols}x{info.Rows}, Channels={info.Channels}, BitDepth={info.BitDepth}");

for (int row = 0; row < info.Rows; row++)
{
    ImageLine line = reader.ReadRow(row);
    int[] scanline = line.Scanline;
    // Process samples in scanline (length = info.SamplesPerRow)
}

reader.End();
```

### Progressive Row-by-Row Writing

```csharp
using Hjg.Pngcs;

var info = new ImageInfo(cols: 256, rows: 256, bitdepth: 8, alpha: false);
using PngWriter writer = FileHelper.CreatePngWriter("output.png", info, allowOverwrite: true);

var line = new ImageLine(info);
for (int row = 0; row < info.Rows; row++)
{
    for (int col = 0; col < info.Cols; col++)
    {
        ImageLineHelper.SetPixel(line, col, col, row, 128);
    }

    writer.WriteRow(line, row);
}

writer.End();
```

### Reading and Writing Metadata Chunks

```csharp
using Hjg.Pngcs;
using Hjg.Pngcs.Chunks;

// Write metadata chunks before writing pixel rows
var info = new ImageInfo(cols: 64, rows: 64, bitdepth: 8, alpha: true);
using (PngWriter writer = FileHelper.CreatePngWriter("meta.png", info, allowOverwrite: true))
{
    PngMetadata meta = writer.GetMetadata();
    meta.SetDpi(300.0);
    meta.SetText(PngChunkTextVar.KEY_Software, "IO.Github.Hcoona.Pngcs");

    var line = new ImageLine(info);
    for (int row = 0; row < info.Rows; row++)
    {
        writer.WriteRow(line, row);
    }

    writer.End();
}

// Read metadata chunks back
using (PngReader reader = FileHelper.CreatePngReader("meta.png"))
{
    reader.ReadSkippingAllRows();
    PngMetadata meta = reader.GetMetadata();
    double[] dpi = meta.GetDpi();
    string software = meta.GetTxtForKey(PngChunkTextVar.KEY_Software);
    reader.End();
}
```

## Verification

[The package test](tests/test_package.py) installs the locally packed
library into a fresh .NET 11 consumer and checks two distinct RGB scanlines.
See the [manual suite](tests/README.md) for the separate image corpus and
the limits of the automated check.

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/Hjg.Pngcs)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/Hjg.Pngcs/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## Authors

1. Hernán J. González (`hgonzalez@gmail.com`) — Original author (PngJ / PngCs)
2. Shuai Zhang (`zhangshuai.ustc@gmail.com`) — Current maintainer

## License

This project is licensed under the GNU General Public License v3.0 or later (`GPL-3.0-or-later`). See [COPYING](https://github.com/hcoona/three/blob/main/COPYING) for details.

The NuGet package is distributed under `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [COPYING.LESSER](https://github.com/hcoona/three/blob/main/COPYING.LESSER) and [LGPL-3.0-linking-exception.txt](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.

Portions of the code are derived from the original Apache License 2.0 release by Hernán J. González; the original license and notice files (`LICENSE.APACHE.txt` and `NOTICE`) are preserved in the package.
