using System.Globalization;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace LiteAgensh.Proofs;

// The verifier reads the same source that the product compiles. Only this
// scalar fragment has a TLA+ interpretation. New syntax needs an explicit rule.
internal static class ContractBridge
{
    private static void Main(string[] args)
    {
        if (args.Length != 2)
            throw new ArgumentException("Expected the transition source and an output directory.");
        var tree = CSharpSyntaxTree.ParseText(File.ReadAllText(args[0]));
        if (tree.GetDiagnostics().Any(d => d.Severity == DiagnosticSeverity.Error))
            throw new InvalidDataException("Could not parse the shipping C# transitions.");
        var unit = tree.GetCompilationUnitRoot();
        var owner = unit.DescendantNodes().OfType<ClassDeclarationSyntax>().Single();
        if (owner.Identifier.ValueText != "Transitions")
            throw new InvalidDataException("Expected the runtime transition class.");

        using var model = File.CreateText(Path.Combine(args[1], "KernelContracts.tla"));
        model.WriteLine("----------------------- MODULE KernelContracts -----------------------");
        model.WriteLine("EXTENDS Integers");
        // TLAPS's SMT backend parses a literal into an OCaml machine integer.
        // Small exact limbs denote the full Int64 range in TLA+ arithmetic.
        const long radix = 1_000_000;
        const long high = long.MaxValue / radix / radix;
        const long middle = long.MaxValue / radix % radix;
        const long low = long.MaxValue % radix;
        model.WriteLine(
            FormattableString.Invariant(
                $"Int64Max == (({high} * {radix} + {middle}) * {radix} + {low})"
            )
        );
        var modules = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var method in owner.Members.Cast<MethodDeclarationSyntax>())
        {
            if (
                !method.Modifiers.Any(SyntaxKind.StaticKeyword)
                || !IsScalar(method.ReturnType)
                || method.ParameterList.Parameters.Any(p => !IsScalar(p.Type))
            )
                throw new InvalidDataException($"Unsupported signature on {method.Identifier}.");
            var name = method.Identifier.ValueText;
            var names = method
                .ParameterList.Parameters.Select(p => p.Identifier.ValueText)
                .ToList();
            var pre = new List<string>();
            var post = new List<string>();
            foreach (var attribute in method.AttributeLists.SelectMany(list => list.Attributes))
            {
                var clauses = attribute.Name.ToString() switch
                {
                    "Requires" => pre,
                    "Ensures" => post,
                    _ => throw new InvalidDataException($"Unknown PAL annotation on {name}."),
                };
                if (
                    attribute.ArgumentList?.Arguments
                        is not [{ Expression: LiteralExpressionSyntax literal }]
                    || literal.Token.Value is not string predicate
                )
                    throw new InvalidDataException($"Expected one literal predicate on {name}.");
                var expression = SyntaxFactory.ParseExpression(predicate, consumeFullText: true);
                if (expression.ContainsDiagnostics)
                    throw new InvalidDataException($"Invalid PAL predicate on {name}.");
                clauses.Add(Render(expression, names, resultAllowed: clauses == post));
            }
            if (post.Count == 0 || !modules.Add($"Func_Transitions_{name}.fst"))
                throw new InvalidDataException($"Missing or ambiguous postcondition on {name}.");
            WriteOperator(model, name + "Pre", names, pre);
            WriteOperator(model, name + "Post", [.. names, "outcome"], post);
        }
        if (modules.Count == 0)
            throw new InvalidDataException("No transitions were checked.");
        model.WriteLine("=====================================================================");
        File.WriteAllLines(Path.Combine(args[1], "modules.txt"), modules);
    }

    private static bool IsScalar(TypeSyntax? type) =>
        type is PredefinedTypeSyntax scalar
        && scalar.Keyword.Kind() is SyntaxKind.LongKeyword or SyntaxKind.BoolKeyword;

    private static void WriteOperator(
        TextWriter output,
        string name,
        List<string> parameters,
        List<string> clauses
    )
    {
        output.WriteLine();
        output.WriteLine($"{name}({string.Join(',', parameters)}) ==");
        foreach (var clause in clauses.DefaultIfEmpty("TRUE"))
            output.WriteLine($"    /\\ {clause}");
    }

    private static string Render(ExpressionSyntax expr, List<string> parameters, bool resultAllowed)
    {
        string Child(ExpressionSyntax value) => Render(value, parameters, resultAllowed);
        return expr switch
        {
            ParenthesizedExpressionSyntax p => Child(p.Expression),
            IdentifierNameSyntax id when parameters.Contains(id.Identifier.ValueText) =>
                id.Identifier.ValueText,
            IdentifierNameSyntax { Identifier.ValueText: "Result" } when resultAllowed => "outcome",
            LiteralExpressionSyntax { Token.Value: long.MaxValue } => "Int64Max",
            LiteralExpressionSyntax literal when literal.Token.Value is int or long =>
                Convert.ToString(literal.Token.Value, CultureInfo.InvariantCulture)!,
            PrefixUnaryExpressionSyntax unary when unary.IsKind(SyntaxKind.LogicalNotExpression) =>
                $"(~{Child(unary.Operand)})",
            PrefixUnaryExpressionSyntax unary when unary.IsKind(SyntaxKind.UnaryMinusExpression) =>
                $"(-{Child(unary.Operand)})",
            BinaryExpressionSyntax binary =>
                $"({Child(binary.Left)} {Operator(binary.Kind())} {Child(binary.Right)})",
            _ => throw new InvalidDataException($"Unsupported PAL expression {expr}."),
        };
    }

    private static string Operator(SyntaxKind kind) =>
        kind switch
        {
            SyntaxKind.LogicalAndExpression => @"/\",
            SyntaxKind.LogicalOrExpression => @"\/",
            SyntaxKind.EqualsExpression => "=",
            SyntaxKind.NotEqualsExpression => "#",
            SyntaxKind.LessThanExpression => "<",
            SyntaxKind.LessThanOrEqualExpression => "<=",
            SyntaxKind.GreaterThanExpression => ">",
            SyntaxKind.GreaterThanOrEqualExpression => ">=",
            SyntaxKind.AddExpression => "+",
            SyntaxKind.SubtractExpression => "-",
            _ => throw new InvalidDataException($"Unsupported PAL operator {kind}."),
        };
}
