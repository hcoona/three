// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System.Collections.Immutable;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Hcoona.Nanopass.Generators;

/// <summary>
/// Entry point for Nanopass incremental generation.
/// </summary>
[Generator]
[SuppressMessage(
    "MicrosoftCodeAnalysisCorrectness",
    "RS1038",
    Justification = "Only the code fix loads workspace services.")]
public sealed class NanopassGenerator : IIncrementalGenerator
{
    internal const string LanguageGeneratedSuffix = ".Nanopass.g.cs";

    private static readonly ImmutableArray<DiagnosticDescriptor> Diagnostics =
    [
        CreateDiagnostic("NP0101", "Unrecognized language"),
        CreateDiagnostic("NP0102", "Invalid language inheritance or entry"),
        CreateDiagnostic("NP0103", "Unrecognized grammar subtraction"),
        CreateDiagnostic("NP0104", "Duplicate grammar addition"),
        CreateDiagnostic("NP0105", "Malformed grammar"),
    ];

    /// <inheritdoc/>
    public void Initialize(IncrementalGeneratorInitializationContext context)
    {
        var inputs = LanguagePipeline.Discover(context);
        var results = LanguagePipeline.Resolve(inputs);
        var models = LanguagePipeline.Models(results);
        var languages = models.Select(static (model, _) =>
            (Hint: model.QualifiedName.Substring("global::".Length) + LanguageGeneratedSuffix,
                Source: new LanguageEmitter(model).Emit()));
        context.RegisterSourceOutput(languages, static (output, language) =>
            output.AddSource(language.Hint, language.Source));
        context.RegisterSourceOutput(
            results.Where(static result => result.Diagnostic != 0).Combine(inputs.Collect()),
            static (output, value) =>
            {
                var (result, locations) = value;
                var location = locations.First(item =>
                    item.Input.QualifiedName == result.QualifiedName).Location;
                output.ReportDiagnostic(Diagnostic.Create(
                    Diagnostics[result.Diagnostic - 1], location.ToLocation(), result.Message));
            });

        var passInputs = context.SyntaxProvider.ForAttributeWithMetadataName(
                PassInputReader.PassAttribute,
                static (syntax, _) => syntax is ClassDeclarationSyntax,
                static (attributeContext, token) => new PassInputReader(
                    attributeContext.SemanticModel.Compilation,
                    (INamedTypeSymbol)attributeContext.TargetSymbol,
                    attributeContext.Attributes[0],
                    includeLocations: false,
                    token).Read())
            .Where(static input => input is { CanEmit: true })
            .WithTrackingName("PassInputs");
        var languageMap = models.Collect().Select(static (items, _) =>
            new LanguagePipeline.ModelMap(items));
        var passes = passInputs.Combine(languageMap)
            .Select(static (value, _) => (
                Input: value.Left!,
                From: value.Right.Find(value.Left!.From.Name),
                To: value.Right.Find(value.Left.To.Name)))
            .Select(static (item, _) => new PassResolver(item.Input, item.From, item.To).Resolve())
            .WithTrackingName("PassResolution")
            .Select(static (model, _) =>
                (Hint: model.Declaration.QualifiedName.Substring("global::".Length)
                    + PassInputReader.GeneratedSuffix, Source: new PassEmitter(model).Emit()))
            .WithTrackingName("PassEmission");
        context.RegisterSourceOutput(passes, static (output, pass) =>
            output.AddSource(pass.Hint, pass.Source));
    }

    [SuppressMessage(
        "MicrosoftCodeAnalysisReleaseTracking",
        "RS2008",
        Justification = "Diagnostics ship with the Nanopass package.")]
    private static DiagnosticDescriptor CreateDiagnostic(string id, string title) =>
        new(id, title, "{0}", "Nanopass", DiagnosticSeverity.Error, isEnabledByDefault: true);
}
