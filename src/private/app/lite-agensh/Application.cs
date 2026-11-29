using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Data.Sqlite;
using YamlDotNet.Core;

namespace LiteAgensh;

internal sealed record Reply(bool Ok, string Code, string Message, JsonNode? Data)
{
    internal static Reply Success(JsonNode? data = null) =>
        new(true, "ok", "", data ?? new JsonObject());

    internal static Reply Failure(Exception error) =>
        new(
            false,
            error switch
            {
                RunError e => e.Code,
                SqliteException { SqliteErrorCode: 5 or 6 } => "busy",
                SqliteException => "storage",
                OperationCanceledException => "cancelled",
                JsonException or FormatException or ArgumentException or OverflowException =>
                    "invalid",
                _ => "error",
            },
            error.Message,
            new JsonObject()
        );
}

internal static class Application
{
    internal static async Task<Reply> ExecuteAsync(string[] args, CancellationToken token = default)
    {
        try
        {
            if (args.Length == 0)
                throw new RunError(
                    "usage",
                    "Expected init, preflight, run, pause, status, tool, finalize, cleanup or mcp."
                );
            var command = args[0];
            var keys = command switch
            {
                "init" => new[] { "config" },
                "tool" => ["state", "name", "json"],
                "mcp" => ["state", "actor", "channel"],
                "preflight" or "run" or "pause" or "status" or "finalize" or "cleanup" => ["state"],
                _ => throw new RunError("usage", "Unknown command."),
            };
            var options = new Dictionary<string, string>(StringComparer.Ordinal);
            for (int i = 1; i < args.Length; i += 2)
            {
                if (
                    i + 1 == args.Length
                    || !args[i].StartsWith("--", StringComparison.Ordinal)
                    || !keys.Contains(args[i][2..], StringComparer.Ordinal)
                    || !options.TryAdd(args[i][2..], args[i + 1])
                )
                    throw new RunError(
                        "usage",
                        "Unknown, duplicate or incomplete command argument."
                    );
            }
            if (options.Count != keys.Length)
                throw new RunError("usage", "Missing command argument.");
            if (command == "init")
            {
                try
                {
                    return Reply.Success(RunContext.Initialize(options["config"]).Status());
                }
                catch (Exception ex)
                    when (ex
                            is JsonException
                                or YamlException
                                or ArgumentException
                                or InvalidCastException
                    )
                {
                    throw new RunError("invalid_config", ex.Message);
                }
            }
            var path = StatePaths.Canonical(options["state"]);
            if (command == "cleanup")
            {
                using var ownership = StatePaths.Lock(path);
                if (!StatePaths.FinishRetirement(path, ownership))
                {
                    var existing = RunContext.Open(path);
                    await EffectScopes.RecoverAsync(existing, token).ConfigureAwait(false);
                    existing.Cleanup(ownership);
                }
                return Reply.Success();
            }
            var run = RunContext.Open(path);
            var controller = new EpochController(
                run,
                new CopilotRuntimeFactory(),
                new VerificationRunnerFactory(run)
            );
            switch (command)
            {
                case "status":
                    return Reply.Success(run.Status());
                case "pause":
                    run.Store.Write(db => EpochState.Signal(db, "Paused", run.Now));
                    return Reply.Success(new JsonObject { ["recorded"] = true });
                case "tool":
                    var input =
                        JsonNode.Parse(options["json"]) as JsonObject
                        ?? throw new RunError("invalid", "Expected JSON object.");
                    return Reply.Success(
                        new Collaboration(run).Call("owner", null, options["name"], input)
                    );
                case "mcp":
                    await McpHost
                        .RunAsync(
                            run,
                            options["actor"],
                            long.Parse(options["channel"], CultureInfo.InvariantCulture),
                            token
                        )
                        .ConfigureAwait(false);
                    return Reply.Success();
                case "preflight":
                    return Reply.Success(
                        await controller.PreflightAsync(token).ConfigureAwait(false)
                    );
                case "finalize":
                    return Reply.Success(
                        await controller.FinalizeAsync(token).ConfigureAwait(false)
                    );
                case "run":
                    await controller.RunAsync(token).ConfigureAwait(false);
                    var status = run.Status();
                    return status.Str("stopReason") == "FaultedClosed"
                        ? new(false, "faulted_closed", "The run stopped on a fault.", status)
                        : Reply.Success(status);
                default:
                    throw new RunError("usage", "Unknown command.");
            }
        }
        catch (Exception ex) when (ex is not OutOfMemoryException)
        {
            return Reply.Failure(ex);
        }
    }
}

internal static class Program
{
    internal static async Task<int> Main(string[] args)
    {
        if (
            args.Length > 0
            && args[0] is PlatformChild.BootstrapArgument or PlatformChild.VerificationArgument
        )
            return await PlatformChild.RunAsync(args).ConfigureAwait(false);
        using var stop = new CancellationTokenSource();
        Console.CancelKeyPress += (_, e) =>
        {
            e.Cancel = true;
            stop.Cancel();
        };
        var reply = await Application.ExecuteAsync(args, stop.Token).ConfigureAwait(false);
        if (args.FirstOrDefault() != "mcp")
            Console.WriteLine(JsonSerializer.Serialize(reply, Wire.Json));
        else if (!reply.Ok)
            Console.Error.WriteLine(reply.Message);
        return reply.Ok ? 0 : 1;
    }
}
