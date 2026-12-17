// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Describes a terminal and its metavariable bindings within a <see cref="LanguageDescriptor"/>.
/// </summary>
/// <param name="Name">The symbol naming the terminal.</param>
/// <param name="MetaVariables">The metavariable prefixes associated with the terminal.</param>
/// <param name="ClrType">The CLR representation type of the terminal, if known.</param>
/// <param name="Predicate">The optional predicate method name validating terminal values.</param>
/// <param name="Prettifier">
/// The optional S-expression prettifier descriptor of the terminal.
/// </param>
public sealed record TerminalDescriptor(
    Symbol Name,
    Seq<Symbol> MetaVariables,
    Type? ClrType = null,
    string? Predicate = null,
    SExpr? Prettifier = null);
