// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass.Tests;

[Language]
[Terminal(typeof(bool), "b", Name = "boolean")]
[Terminal(typeof(Symbol), "x", Name = "variable", Predicate = nameof(IsVariable))]
[Terminal(typeof(Symbol), "p", Name = "primitive", Predicate = nameof(IsPrimitive))]
[NonTerminalDef(
    "Expr",
    ["e"],
    "v",
    "x",
    "p",
    "(lambda (x) e)",
    "(and e0 e1)",
    "(or e0 e1)",
    "(not e)",
    "(e0 e1)")]
[NonTerminalDef("Value", ["v"], "b")]
public static partial class BooleanLambdaLanguage
{
    private static bool IsPrimitive(Symbol symbol) =>
        string.Equals(symbol.Name, "+", StringComparison.Ordinal);

    private static bool IsVariable(Symbol symbol) => !IsPrimitive(symbol);
}
