using System.IO.Pipes;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace LiteAgensh;

// Git guards must live in coordinator-owned processes. A forwarded call
// includes both the domain operation and its peer delivery transaction.
internal sealed class CoordinatorPipe : IAsyncDisposable
{
    private readonly CancellationTokenSource stop = new();
    private readonly LocalPipeName address;
    private readonly NamedPipeServerStream first;
    private readonly Collaboration tools;
    private readonly List<Task> clients = [];
    private Task? serving;

    internal CoordinatorPipe(RunContext run)
    {
        tools = new(run);
        try
        {
            address = LocalPipeName.Coordinator(run);
            first = Listen();
        }
        catch (Exception error)
        {
            address?.Dispose();
            stop.Dispose();
            if (
                error is IOException
                    or SocketException
                    or UnauthorizedAccessException
                    or ArgumentException
                    or NotSupportedException
            )
                throw new RunError(
                    "unavailable",
                    "Cannot bind the local coordinator pipe. Check the temporary directory."
                );
            throw;
        }
    }

    private NamedPipeServerStream Listen() =>
        new(
            address.Name,
            PipeDirection.InOut,
            NamedPipeServerStream.MaxAllowedServerInstances,
            PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );

    // Binding is a prerequisite for activation, not permission to serve
    // against the previous epoch. Only the owner starts and stops this loop.
    internal Task Start() => serving ??= ServeAsync(stop.Token);

    private async Task ServeAsync(CancellationToken token)
    {
        var pending = first;
        try
        {
            while (true)
            {
                var pipe = pending;
                try
                {
                    await pipe.WaitForConnectionAsync(token).ConfigureAwait(false);
                    token.ThrowIfCancellationRequested();
                    // Keep the listener alive even for a very short request.
                    pending = Listen();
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
        using var address = LocalPipeName.Coordinator(run);
        await using var pipe = new NamedPipeClientStream(
            ".",
            address.Name,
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

    internal async Task StopAsync()
    {
        if (stop.IsCancellationRequested)
            return;
        try
        {
            await stop.CancelAsync().ConfigureAwait(false);
        }
        finally
        {
            if (serving is null)
                await first.DisposeAsync().ConfigureAwait(false);
            else
            {
                try
                {
                    await serving.ConfigureAwait(false);
                }
                finally
                {
                    await Task.WhenAll(clients).ConfigureAwait(false);
                }
            }
        }
    }

    public async ValueTask DisposeAsync()
    {
        using (address)
        using (stop)
        {
            await StopAsync().ConfigureAwait(false);
        }
    }
}
