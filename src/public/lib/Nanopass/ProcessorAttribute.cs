// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Marks a synthesized or custom processor method on a pass.
/// </summary>
/// <remarks>
/// Unbound optional parameters use their defaults, and unbound params parameters are empty.
/// </remarks>
/// <param name="from">The input grammar kind, or null to infer it from the signature.</param>
/// <param name="to">The output grammar kind, or null to infer it from the signature.</param>
[AttributeUsage(AttributeTargets.Method, Inherited = false)]
public sealed class ProcessorAttribute(string? from = null, string? to = null) : Attribute
{
    /// <summary>
    /// Gets the declared input grammar kind.
    /// </summary>
    public string? From { get; } = from;

    /// <summary>
    /// Gets the declared output grammar kind.
    /// </summary>
    public string? To { get; } = to;

    /// <summary>
    /// Gets or initializes the extra return values used by synthesized clauses.
    /// </summary>
    public object?[]? DefaultExtraReturns { get; init; }
}
