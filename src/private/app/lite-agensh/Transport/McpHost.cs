using System.Reflection;
using System.Text.Json;
using System.Text.Json.Nodes;
using ModelContextProtocol;
using ModelContextProtocol.Protocol;
using ModelContextProtocol.Server;

namespace LiteAgensh;

internal static class McpHost
{
    internal static async Task RunAsync(
        RunContext run,
        string actor,
        long channel,
        CancellationToken token
    )
    {
        EffectScopes.RegisterChannel(run, actor, channel);
        var tools = new Collaboration(run);
        using var one = new SemaphoreSlim(1);
        var options = new McpServerOptions
        {
            ServerInfo = new Implementation
            {
                Name = "LiteAgensh",
                Version = Assembly.GetExecutingAssembly().GetName().Version!.ToString(),
            },
            Handlers = new()
            {
                ListToolsHandler = (_, _) =>
                    ValueTask.FromResult(new ListToolsResult { Tools = ToolDescription.List() }),
                CallToolHandler = async (request, ct) =>
                {
                    await one.WaitAsync(ct).ConfigureAwait(false);
                    try
                    {
                        string name = request.Params?.Name
                            ?? throw new RunError("invalid", "Tool name required.");
                        var input = JsonSerializer
                            .SerializeToNode(request.Params.Arguments, Wire.Json)
                            ?.AsObject()
                            ?? new JsonObject();
                        var data = Proposals.RequiresCoordinator(name, input)
                            ? await CoordinatorPipe
                                .ForwardAsync(run, actor, channel, name, input, ct)
                                .ConfigureAwait(false)
                            : tools.Call(actor, channel, name, input);
                        return Result(Reply.Success(data));
                    }
                    catch (Exception ex)
                    {
                        if (ex is IOException or OperationCanceledException)
                            run.Store.Write(db =>
                            {
                                if (
                                    db.Number(
                                        """
                                        SELECT count(*) FROM peers WHERE peer=$1 AND chan_token=$2
                                        AND turn_snap>=0
                                        """,
                                        actor,
                                        channel
                                    ) == 1
                                )
                                    EpochState.Stop(db, "FaultedClosed");
                            });
                        return Result(Reply.Failure(ex));
                    }
                    finally
                    {
                        one.Release();
                    }
                },
            },
        };
        await using var server = McpServer.Create(new StdioServerTransport("LiteAgensh"), options);
        await server.RunAsync(token).ConfigureAwait(false);
    }

    private static CallToolResult Result(Reply reply) =>
        new()
        {
            IsError = !reply.Ok,
            Content = [new TextContentBlock { Text = JsonSerializer.Serialize(reply, Wire.Json) }],
        };
}
