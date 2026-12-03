// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Describes a nonterminal and its productions within a <see cref="LanguageDescriptor"/>.
/// </summary>
/// <param name="Name">The symbol naming the nonterminal.</param>
/// <param name="MetaVariables">The metavariable prefixes associated with the nonterminal.</param>
/// <param name="Productions">The ordered production descriptors of the nonterminal.</param>
public sealed record NonTerminalDescriptor(
    Symbol Name,
    Seq<Symbol> MetaVariables,
    Seq<ProductionDescriptor> Productions);
