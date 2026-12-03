// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Extends, adds, or removes productions on a nonterminal in a derived Nanopass language.
/// </summary>
/// <param name="name">The name of the nonterminal to declare or modify.</param>
[AttributeUsage(AttributeTargets.Class, AllowMultiple = true, Inherited = false)]
public sealed class ExtendNonTerminalAttribute(string name) : Attribute
{
    /// <summary>
    /// Gets the name of the nonterminal to declare or modify.
    /// </summary>
    public string Name { get; } = name;

    /// <summary>
    /// Gets or initializes the metavariable prefixes introduced for the nonterminal.
    /// </summary>
    public string[]? MetaVars { get; init; }

    /// <summary>
    /// Gets or initializes the S-expression production patterns to remove from the nonterminal.
    /// </summary>
    public string[]? Remove { get; init; }

    /// <summary>
    /// Gets or initializes the S-expression production patterns to add to the nonterminal.
    /// </summary>
    public string[]? Add { get; init; }
}
