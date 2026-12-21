using System.IO.Pipes;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace LiteAgensh;

// Git guards must live in coordinator-owned processes. A forwarded call
// includes both the domain operation and its peer delivery transaction.
internal sealed class CoordinatorPipe : IAsyncDisposable
{
    private readonly CancellationTokenSource stop = new();
    private readonly Task serving;
    private readonly RunContext run;
    private readonly Collaboration tools;
    private readonly List<Task> clients = [];

    private static string Name(RunContext run) => "lite-agensh-" + run.Id;

    internal CoordinatorPipe(RunContext run)
    {
        this.run = run;
        tools = new(run);
        serving = ServeAsync(stop.Token);
    }

    private async Task ServeAsync(CancellationToken token)
    {
        try
        {
            while (!token.IsCancellationRequested)
            {
                var pipe = new NamedPipeServerStream(
                    Name(run),
                    PipeDirection.InOut,
                    NamedPipeServerStream.MaxAllowedServerInstances,
                    PipeTransmissionMode.Byte,
                    PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
                );
                try
                {
                    await pipe.WaitForConnectionAsync(token).ConfigureAwait(false);
                }
                catch
                {
                    await pipe.DisposeAsync().ConfigureAwait(false);
                    throw;
                }
                clients.RemoveAll(t => t.IsCompletedSuccessfully);
                clients.Add(Task.Run(() => HandleAsync(pipe, token), CancellationToken.None));
            }
        }
        catch (OperationCanceledException) when (token.IsCancellationRequested) { }
    }

    private async Task HandleAsync(NamedPipeServerStream pipe, CancellationToken token)
    {
        await using var owned = pipe;
        try
        {
            using var reader = new StreamReader(pipe, Encoding.UTF8, leaveOpen: true);
            await using var writer = new StreamWriter(
                pipe,
                new UTF8Encoding(false),
                leaveOpen: true
            )
            {
                AutoFlush = true,
            };
            var text = await reader.ReadLineAsync(token).ConfigureAwait(false);
            if (text == null)
                return;
            var request = JsonNode.Parse(text)!.AsObject();
            Reply reply;
            try
            {
                var name = request.Require("name");
                var input = request["input"]!.AsObject();
                if (!Proposals.RequiresCoordinator(name, input))
                    throw new RunError("invalid", "Unknown forwarded operation.");
                var data = tools.Call(
                    request.Require("actor"),
                    request.Num("channel") ?? throw new RunError("stale", "Missing channel."),
                    name,
                    input
                );
                reply = Reply.Success(data);
            }
            catch (Exception ex)
            {
                reply = Reply.Failure(ex);
            }
            await writer
                .WriteLineAsync(JsonSerializer.Serialize(reply, Wire.Json).AsMemory(), token)
                .ConfigureAwait(false);
        }
        catch (Exception error)
            when (error
                    is IOException
                        or OperationCanceledException
                        or JsonException
                        or InvalidOperationException
            )
        { }
    }

    internal static async Task<JsonObject> ForwardAsync(
        RunContext run,
        string actor,
        long channel,
        string name,
        JsonObject input,
        CancellationToken token
    )
    {
        using var wait = CancellationTokenSource.CreateLinkedTokenSource(token);
        wait.CancelAfter(TimeSpan.FromSeconds(30));
        await using var pipe = new NamedPipeClientStream(
            ".",
            Name(run),
            PipeDirection.InOut,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
        await pipe.ConnectAsync(wait.Token).ConfigureAwait(false);
        using var reader = new StreamReader(pipe, Encoding.UTF8, leaveOpen: true);
        await using var writer = new StreamWriter(pipe, new UTF8Encoding(false), leaveOpen: true)
        {
            AutoFlush = true,
        };
        var request = new JsonObject
        {
            ["actor"] = actor,
            ["channel"] = channel,
            ["name"] = name,
            ["input"] = input.DeepClone(),
        };
        await writer
            .WriteLineAsync(request.ToJsonString().AsMemory(), wait.Token)
            .ConfigureAwait(false);
        var line = await reader.ReadLineAsync(wait.Token).ConfigureAwait(false)
            ?? throw new EndOfStreamException("Coordinator reply was lost.");
        var reply = JsonSerializer.Deserialize<Reply>(line, Wire.Json)
            ?? throw new InvalidDataException("Invalid coordinator reply.");
        return reply.Ok ? reply.Data!.AsObject() : throw new RunError(reply.Code, reply.Message);
    }

    public async ValueTask DisposeAsync()
    {
        await stop.CancelAsync().ConfigureAwait(false);
        try
        {
            await serving.ConfigureAwait(false);
            await Task.WhenAll(clients).ConfigureAwait(false);
        }
        finally
        {
            stop.Dispose();
        }
    }
}
