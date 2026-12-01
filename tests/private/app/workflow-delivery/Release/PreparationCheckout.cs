using System.Text.Json;
using WorkflowDelivery.CI;
using WorkflowDelivery.Repository;
using GitFixture = WorkflowDelivery.Tests.Repository.GitReaderTests.GitFixture;

namespace WorkflowDelivery.Tests.Release;

internal static class PreparationCheckout
{
    private static readonly EnumerationOptions NoLinks = new()
    {
        RecurseSubdirectories = true,
        AttributesToSkip = FileAttributes.ReparsePoint,
        IgnoreInaccessible = false,
    };

    internal static async Task<string> CommitVerificationAsync(GitFixture repo, string directory,
        string ecosystem, string owner, string? nativePreset, params string[] parents)
    {
        string preset = ecosystem + "/verified-package-v1";
        const string module = "models/Package.tla";
        const string configuration = "models/Package.cfg";
        var registration = new VerificationPreset(nativePreset, [new(new(owner, "model", "linux"),
            "ubuntu-latest", true, [], [], new(VerificationKind.ModelCheck, "models", module,
                configuration, [], ["positive"], ["report.json"]))]);
        await repo.SetAsync(directory + "/workflow-delivery.quality.yml", $"""
            schema: workflow-delivery/v3/quality-selection
            ecosystems:
              {ecosystem}:
                preset: {preset}
            """);
        const string catalog = "src/private/app/workflow-delivery/Repository/verification-presets";
        await repo.SetAsync(catalog + "/" + preset + ".json", JsonSerializer.Serialize(
            registration, TransferJson.Default.VerificationPreset));
        await repo.SetAsync(module, "---- MODULE Package ----\nVARIABLE x\n" +
            "Init == x = TRUE\nNext == UNCHANGED x\n====\n");
        await repo.SetAsync(configuration, "INIT Init\nNEXT Next\n");
        foreach (string path in new[] { "mise.toml", "mise.lock", "eng/scripts/tla.py",
            "eng/scripts/locked_tool_versions.py" })
            await repo.SetAsync(path, File.ReadAllText(Path.Combine(
                RepositoryToolSelection.SourceRoot, path)));
        string revision = await repo.CommitAsync(parents);
        await repo.GitAsync("reset", "--hard", revision);
        return revision;
    }

    // Native preparation writes generated files into some checkouts. Copy the committed
    // seed, including its Git metadata, so those rows do not share writes or rerun Git setup.
    internal static string Copy(string seed, string root)
    {
        string checkout = Path.Combine(root, "checkout with spaces");
        CopyDirectory(seed, checkout);
        return checkout;
    }

    internal static void Delete(string root)
    {
        if (!Directory.Exists(root))
            return;
        foreach (string file in Directory.EnumerateFiles(root, "*", NoLinks))
            File.SetAttributes(file, FileAttributes.Normal);
        Directory.Delete(root, recursive: true);
    }

    private static void CopyDirectory(string source, string destination)
    {
        Directory.CreateDirectory(destination);
        foreach (string file in Directory.EnumerateFiles(source))
        {
            string target = Path.Combine(destination, Path.GetFileName(file));
            File.Copy(file, target);
            File.SetAttributes(target, FileAttributes.Normal);
        }
        foreach (string directory in Directory.EnumerateDirectories(source))
            CopyDirectory(directory, Path.Combine(destination, Path.GetFileName(directory)));
    }
}
