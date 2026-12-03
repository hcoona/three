// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass.Generators;

internal sealed record PassModel(
    PassInput Declaration,
    LanguageModel? SourceLanguage,
    LanguageModel? TargetLanguage,
    PassModel.Kind? InputKind,
    PassModel.Kind? OutputKind,
    PassInput.Method? Run,
    string? EntryCall,
    string? InterfaceCall,
    EquatableArray<PassModel.Processor> Processors,
    EquatableArray<PassModel.Problem> Problems)
{
    internal sealed record Kind(
        string Name, PassType Type, LanguageModel.NonTerminal? NonTerminal);

    internal sealed record Processor(
        string Name,
        Kind From,
        Kind To,
        PassType Result,
        EquatableArray<PassInput.Parameter> Parameters,
        PassInput.Method? Method,
        EquatableArray<string> Defaults,
        EquatableArray<Alternative> Alternatives = default)
    {
        internal bool IsSynthesized => this.Method is null || this.Method.IsPartialDeclaration;
    }

    internal sealed record Clause(
        PassInput.Method Method, PassInput.Rewrite Rewrite, LanguageModel.Production? Rule);

    internal sealed record Alternative(
        string? Condition,
        EquatableArray<(string? Guard, string Call)> Rewrites,
        SynthesizedReturn? Fallback);

    internal sealed record SynthesizedReturn(
        string Expression,
        (string Variable, string Call)? Subprocessor = null,
        bool UsesDefaults = false);

    internal sealed record Problem(
        int Number, LocationInfo Location, string Message, string? Stub = null);
}
