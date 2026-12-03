// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Supplies a rewrite parameter by recursively processing a production field.
/// </summary>
[AttributeUsage(AttributeTargets.Parameter, Inherited = false)]
public sealed class RecurAttribute : Attribute
{
    /// <summary>
    /// Gets or initializes the input production field name.
    /// </summary>
    public string? Field { get; init; }

    /// <summary>
    /// Gets or initializes the name of the processor to call.
    /// </summary>
    public string? Processor { get; init; }

    /// <summary>
    /// Gets or initializes the names of arguments to forward to the processor.
    /// </summary>
    public string[]? Arguments { get; init; }
}
