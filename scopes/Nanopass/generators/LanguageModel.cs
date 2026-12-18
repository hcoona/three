// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass.Generators;

internal sealed record LanguageModel(
    string Name,
    string QualifiedName,
    string Namespace,
    string Accessibility,
    EquatableArray<string> Containers,
    string Entry,
    EquatableArray<LanguageModel.Terminal> Terminals,
    EquatableArray<LanguageModel.NonTerminal> NonTerminals)
{
    internal enum Declaration
    {
        None,
        Union,
        Struct,
    }

    internal sealed record Terminal(
        string Name,
        string Type,
        EquatableArray<string> MetaVars,
        string? Predicate,
        string? Prettifier,
        string Owner);

    internal sealed record NonTerminal(
        string Name,
        EquatableArray<string> MetaVars,
        EquatableArray<Production> Productions,
        Declaration Declared);

    internal sealed record Production(
        string Name,
        string Syntax,
        string? Pretty,
        Handler? PrettyHandler,
        EquatableArray<Field> Fields,
        Field? Alternative,
        string RecordPath,
        bool IsDeclared,
        bool IsImplicit);

    internal sealed record Handler(string Name, string Owner, string? Binding = null);

    internal sealed record Field(
        string MetaVar,
        string Property,
        string Target,
        bool IsNonTerminal,
        int SequenceDepth,
        bool IsMaybe);
}
