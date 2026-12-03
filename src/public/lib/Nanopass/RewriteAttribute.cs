// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Marks a method as a rewrite clause for a pass processor.
/// </summary>
[AttributeUsage(AttributeTargets.Method, AllowMultiple = true, Inherited = false)]
public sealed class RewriteAttribute : Attribute
{
    /// <summary>
    /// Initializes a new instance of the <see cref="RewriteAttribute"/> class
    /// without an explicit production type.
    /// </summary>
    public RewriteAttribute()
    {
    }

    /// <summary>
    /// Initializes a new instance of the <see cref="RewriteAttribute"/> class
    /// for the specified production type.
    /// </summary>
    /// <param name="productionType">The input production type recognized by the clause.</param>
    public RewriteAttribute(Type productionType)
    {
        this.ProductionType = productionType;
    }

    /// <summary>
    /// Gets the explicit production type, if one was specified.
    /// </summary>
    public Type? ProductionType { get; }

    /// <summary>
    /// Gets or initializes the name of the processor that owns this clause.
    /// </summary>
    public string? Processor { get; init; }

    /// <summary>
    /// Gets or initializes the name of a method that tests whether this clause applies.
    /// </summary>
    public string? Guard { get; init; }

    /// <summary>
    /// Gets or initializes the order in which the clause is tested against its peers.
    /// </summary>
    public int Order { get; init; }

    /// <summary>
    /// Gets or initializes a value indicating whether this is the fallback clause.
    /// </summary>
    public bool IsElse { get; init; }
}
