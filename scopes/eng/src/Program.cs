using System.Text.Json;

namespace Eng;

internal static class Program
{
    public static async Task<int> Main(string[] args)
    {
        if (args is ["agent", "hook", "start" or "stop"])
        {
            return await AgentHook.RunAsync(args[2] == "start");
        }

        var status = args is ["agent", "status", "--base", _] or ["agent", "status", "--base", _, "--handoff", _];
        var execute = args is ["execute", "pytest" or "node" or "dotnet" or "ruby"] or ["assess"];
        var planning = PlanRequest.Parse(args);
        var trace = planning != null || args is ["verify", "trace"] or ["trace", _];
        var layout = args is ["verify", "layout"];
        var includeScopes = layout || args is ["verify", "catalog", "--include-scopes"];
        if (!status && !execute && !trace && !includeScopes && args is not (["context", _] or ["verify", "catalog"]))
        {
            const string usage = "Usage: eng context <path> | eng verify catalog [--include-scopes] | eng verify layout"
                + " | eng verify trace | eng trace <path> | eng impact --snapshot"
                + " | eng impact --base REV [--prior-stdin] | eng plan --base REV [--prior-stdin]"
                + " | eng plan --base BASE --head HEAD --candidate MERGE --attempt LABEL"
                + " | eng execute pytest | eng execute node | eng execute dotnet | eng execute ruby | eng assess"
                + " | eng agent status --base REV [--handoff DIR] | eng agent hook start | eng agent hook stop";
            if (args is ["--help"] or ["-h"])
            {
                Console.WriteLine(usage);
                return 0;
            }

            Console.Error.WriteLine(usage);
            return 2;
        }

        // A sealed native order does not interpret catalog declarations.
        var result = args switch
        {
            _ when status => await AgentStatus.RunAsync(args[3], args.Length == 6 ? args[5] : null),
            ["assess"] => await AssessmentCommand.RunAsync(Console.OpenStandardInput()),
            ["execute", "pytest"] => await PytestExecution.RunAsync(Console.OpenStandardInput()),
            ["execute", "node"] => await NodeExecution.RunAsync(Console.OpenStandardInput()),
            ["execute", "ruby"] => await RubyExecution.RunAsync(Console.OpenStandardInput()),
            ["execute", "dotnet"] => await DotnetExecution.RunAsync(Console.OpenStandardInput()),
            _ => await RunAsync(args[0] is "context" or "trace" ? args[1] : null, Environment.CurrentDirectory,
                ProcessRunner.RunAsync, new Disk(), includeScopes, layout, trace ? TraceReader.ReadAsync : null, planning),
        };
        var output = Console.OpenStandardOutput();
        await output.WriteAsync(result.Serialize());
        await output.WriteAsync("\n"u8.ToArray());
        await output.FlushAsync();
        return result.ExitCode;
    }

    internal static async Task<Result> RunAsync(string? query, string cwd, RunProcess run, IFiles files,
        bool includeScopes = false, bool layout = false, ReadDocuments? documents = null,
        PlanRequest? planning = null, Stream? prior = null)
    {
        Checkout checkout;
        try
        {
            checkout = await Checkout.OpenAsync(cwd, run, files, rejectWarnings: planning != null);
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
            return Result.Error(new("catalog-evaluation", stage + ex.Message, CatalogReader.Export));
        }

        var registrations = new Registrations(catalog);
        if (query != null && documents == null)
        {
            var claims = checkout.ReadClaims(registrations);
            var local = checkout.ReadLocal(registrations, query, claims);
            return new Ownership(registrations, claims).Context(local);
        }

        // The inventory supplies the identity claims too, including failed reads.
        var needsScopes = includeScopes || documents != null;
        var inventory = await checkout.ReadInventoryAsync(registrations, needsScopes, layout || documents != null);
        var ownership = new Ownership(registrations, inventory.Files);
        var verified = ownership.Verify(inventory, needsScopes);
        if (documents == null || verified.Scopes == null)
        {
            return verified;
        }

        Result Lookup(string path) => ownership.Context(checkout.ReadLocal(registrations, path, inventory.Files));
        var result = await TraceReader.VerifyAsync(checkout.Root, verified.Scopes, inventory.Names!, query, Lookup,
            documents);
        return planning == null || result.Trace == null ? result
            : await Planning.ReadAsync(planning, checkout.Root, run, inventory.Names!, Lookup, result.Trace, prior);
    }
}
