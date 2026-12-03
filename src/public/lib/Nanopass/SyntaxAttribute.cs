// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Specifies the S-expression syntax pattern for a Nanopass production record.
/// </summary>
/// <param name="pattern">
/// The S-expression grammar pattern, optionally followed by <c>=&gt;</c> and a prettifier.
/// </param>
[AttributeUsage(AttributeTargets.Class, Inherited = false)]
public sealed class SyntaxAttribute(string pattern) : Attribute
{
    /// <summary>
    /// Gets the S-expression grammar pattern matched and rendered by the production.
    /// </summary>
    public string Pattern { get; } = pattern;

    /// <summary>
    /// Gets or initializes an optional explicit production name.
    /// </summary>
    public string? Name { get; init; }
}
