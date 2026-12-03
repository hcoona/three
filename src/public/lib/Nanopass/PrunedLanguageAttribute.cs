// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Derives a Nanopass language containing only the terminals and nonterminals reachable from the
/// source language entry.
/// </summary>
/// <param name="sourceLanguage">
/// The type of the source <see cref="LanguageAttribute"/> class to prune.
/// </param>
[AttributeUsage(AttributeTargets.Class, AllowMultiple = true, Inherited = false)]
public sealed class PrunedLanguageAttribute(Type sourceLanguage) : Attribute
{
    /// <summary>
    /// Gets the type of the source language being pruned.
    /// </summary>
    public Type SourceLanguage { get; } = sourceLanguage;
}
