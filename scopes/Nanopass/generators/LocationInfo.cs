// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.Text;

namespace Hcoona.Nanopass.Generators;

internal readonly record struct LocationInfo(string Path, TextSpan Span, LinePositionSpan Lines)
{
    internal static LocationInfo From(Location location) =>
        new(location.GetLineSpan().Path, location.SourceSpan, location.GetLineSpan().Span);

    internal Location ToLocation() => Location.Create(this.Path, this.Span, this.Lines);
}
