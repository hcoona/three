using System.Text.Json;

namespace Eng;

internal static class Program
{
    public static async Task<int> Main(string[] args)
    {
        if (args is not (["context", _] or ["verify", "catalog"]))
        {
            const string usage = "Usage: eng context <path> | eng verify catalog";
            if (args is ["--help"] or ["-h"])
            {
                Console.WriteLine(usage);
                return 0;
            }

            Console.Error.WriteLine(usage);
            return 2;
        }

        var result = await RunAsync(args[0] == "context" ? args[1] : null, Environment.CurrentDirectory,
            ProcessRunner.RunAsync, new Disk());
        var output = Console.OpenStandardOutput();
        await output.WriteAsync(result.Serialize());
        await output.WriteAsync("\n"u8.ToArray());
        await output.FlushAsync();
        return result.ExitCode;
    }

    internal static async Task<Result> RunAsync(string? query, string cwd, RunProcess run, IFiles files)
    {
        Checkout checkout;
        try
        {
            checkout = await Checkout.OpenAsync(cwd, run, files);
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is InvalidDataException)
        {
            return Result.Error(new("checkout-unavailable", ex.Message));
        }

        Catalog catalog;
        try
        {
            catalog = await CatalogReader.ReadAsync(checkout.Root, run);
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is InvalidDataException or JsonException)
        {
            var stage = ex is JsonException ? "Invalid catalog export. " : "";
            return Result.Error(new("catalog-evaluation", stage + ex.Message, "verification/catalog/Export.pkl"));
        }

        var registrations = new Registrations(catalog);
        if (query != null)
        {
            var claims = checkout.ReadClaims(registrations);
            var local = checkout.ReadLocal(registrations, query, claims);
            return new Ownership(registrations, claims).Context(local);
        }

        // The inventory supplies the identity claims too, including failed reads.
        var inventory = await checkout.ReadInventoryAsync(registrations);
        return new Ownership(registrations, inventory.Files).Verify(inventory);
    }
}
