// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Customizes pretty-printed S-expression unparsing for a Nanopass production record.
/// </summary>
/// <param name="template">
/// An optional S-expression prettifier template rendered instead of the raw syntax pattern.
/// </param>
[AttributeUsage(AttributeTargets.Class, Inherited = false)]
public sealed class PrettyAttribute(string? template = null) : Attribute
{
    /// <summary>
    /// Gets the S-expression prettifier template, or <see langword="null"/> when a handler is used.
    /// </summary>
    public string? Template { get; } = template;

    /// <summary>
    /// Gets or sets the static handler that transforms the production's S-expression.
    /// The handler takes one <see cref="SExpr"/> with recursively prettified fields.
    /// </summary>
    public string? PrettyHandler { get; set; }
}
