using System.Text.Json;
using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

internal sealed record Z3Suite(string Module, string[] Cases, string[] Inputs);

// The Python caller owns proof discovery across project languages. Read the declaration
// without importing a suite; only the selected candidate executor runs its proof code.
internal static class Z3ProofReader
{
    private const string SuiteSuffix = "/proofs/z3/suite.py";
    private const string Launcher = "eng/scripts/z3_proofs.py";
    private const string Control = "src/private/app/workflow-delivery/";
    private static readonly string[] SharedControls = [
        ".github/workflows/ci.yml", ".config/uv/uv.toml", "uv.toml",
        Control + "Repository/CiScope.cs", Control + "Repository/Z3ProofReader.cs",
        Control + "Repository/PythonRepositoryReader.cs",
        Control + "Repository/PythonFactsAssembler.cs", Control + "CI/VerificationExecution.cs",
        Control + "Core/CI/VerificationOperation.cs",
        Control + "CI/Callers/VerificationCiCaller.cs"];

    internal static async Task<Z3Suite[]> DiscoverAsync(GitMaterialization checkout,
        CancellationToken token)
    {
        var modules = checkout.Revision.Entries.Select(entry => entry.Path).Where(path =>
            path.StartsWith("src/", StringComparison.Ordinal) &&
            path.EndsWith(SuiteSuffix, StringComparison.Ordinal)).ToHashSet(StringComparer.Ordinal);
        if (modules.Count == 0) return [];
        if (await checkout.ReadOptionalTextAsync(Launcher, token) is null)
            throw new InvalidDataException("Missing committed Z3 launcher.");
        string output = await NativeProcess.RunAsync("python", checkout.Root,
            ["-I", Launcher, "list", "--json", "--tracked"], token);
        Z3Suite[] suites = JsonSerializer.Deserialize(output, TransferJson.Default.Z3SuiteArray) ??
            throw new InvalidDataException("Missing committed Z3 discovery result.");
        foreach (Z3Suite suite in suites)
            if (!modules.Remove(suite.Module) ||
                !suite.Inputs.Contains(suite.Module, StringComparer.Ordinal))
                throw new InvalidDataException("Unexpected Z3 suite or missing module input.");
        if (modules.Count != 0)
            throw new InvalidDataException("Committed Z3 suites missing from discovery: " +
                string.Join(", ", modules));
        return suites;
    }

    internal static async Task<VerificationInputs?> BindAsync(GitMaterialization checkout,
        VerificationInputs? previous, CancellationToken token)
    {
        Z3Suite[] suites = await DiscoverAsync(checkout, token);
        if (suites.Length == 0) return previous;
        var entries = checkout.Revision.Entries.ToDictionary(entry => entry.Path,
            StringComparer.Ordinal);
        var versions = await VerificationInputs.ReadVersionsAsync(checkout,
            ["python", "uv", "z3-solver"], token);
        var units = new List<VerificationUnit>(previous?.Units ?? []);
        var bindings = new Dictionary<string, List<CheckKey>>(StringComparer.Ordinal);
        foreach (Z3Suite suite in suites)
        {
            string project = suite.Module[..^SuiteSuffix.Length];
            var key = new CheckKey("z3:" + project, "z3-proof", "linux");
            var operation = new VerificationOperation(VerificationKind.Z3Proof, "z3-proofs-linux",
                suite.Module, null, suite.Inputs, suite.Cases, ["verification-cases.json"]);
            operation.Validate("ubuntu-latest");
            foreach (string path in operation.FileInputs().Concat(operation.Inputs)
                .Concat(SharedControls.Where(entries.ContainsKey)).Distinct(StringComparer.Ordinal))
            {
                RequireRegular(path);
                if (!bindings.TryGetValue(path, out var consumers))
                    bindings.Add(path, consumers = []);
                consumers.Add(key);
            }
            units.Add(new("z3-proof-v1", new(key, versions, "ubuntu-latest", true, [],
                Verification: operation), []));
        }
        return new(checkout.Revision.Commit, [.. units], [.. previous?.Inputs ?? [],
            .. bindings.Select(pair => new SharedInput(pair.Key, [], [.. pair.Value]))]);

        void RequireRegular(string path)
        {
            if (!entries.TryGetValue(path, out GitEntry? entry) || entry.ObjectType != "blob" ||
                entry.Mode is not ("100644" or "100755"))
                throw new InvalidDataException("Missing regular Z3 verification input: " + path);
        }
    }
}
