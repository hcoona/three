// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Describes the resolved grammar of a Nanopass language.
/// </summary>
/// <param name="Name">The symbol naming the language.</param>
/// <param name="Entry">The symbol naming the entry nonterminal.</param>
/// <param name="Terminals">The terminal descriptors declared by the language.</param>
/// <param name="NonTerminals">The nonterminal descriptors declared by the language.</param>
public sealed record LanguageDescriptor(
    Symbol Name,
    Symbol Entry,
    Seq<TerminalDescriptor> Terminals,
    Seq<NonTerminalDescriptor> NonTerminals);
