using System.Diagnostics;
using System.Globalization;
using System.IO.Pipes;
using System.Text;
using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class McpStdioTests
{
    private static readonly string[] ExpectedToolNames =
    [
        "org_status",
        "task_mutate",
        "task_query",
        "message_post",
        "message_query",
        "context_publish",
        "context_query",
        "proposal_mutate",
        "proposal_query",
    ];

    [TestMethod]
    public async Task HelperRegistersListsToolsAndRejectsFencedMutationOverStdio()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("workerCount: 1\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        run.Store.Write(db =>
        {
            db.Execute(
                "UPDATE epochs SET phase = 'Open' WHERE epoch = (SELECT MAX(epoch) FROM epochs)"
            );
            db.Execute(
                "UPDATE peers SET chan_token = 1, saved_session_id = 'fixture' WHERE peer "
                    + "= 'worker1'"
            );
            db.Execute(
                """
                INSERT INTO session_meters VALUES('fixture', 'worker1', 'fixture-sdk', 0, 'Idle')
                """
            );
        });

        using var root = Process.Start(RuntimeStart(fixture.State))
            ?? throw new InvalidOperationException(
                "Could not launch the controlled MCP process tree."
            );
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var diagnostics = root.StandardError.ReadToEndAsync();
        try
        {
            var marker = await root
                .StandardOutput.ReadLineAsync(deadline.Token)
                .ConfigureAwait(false);
            Assert.IsTrue(
                int.TryParse(marker, CultureInfo.InvariantCulture, out var runtimePid),
                marker
            );
            using var runtime = Process.GetProcessById(runtimePid);
            run.Store.Write(db =>
                db.Execute(
                    """
                    UPDATE effect_scopes SET state = 'Active', pid = $1, start_ticks = $2,
                    boot_id = $3
                    WHERE scope_id = 'runtime'
                    """,
                    runtimePid,
                    ProcessIdentity.StartTicks(runtime),
                    ProcessIdentity.BootId
                )
            );
            await root.StandardInput.WriteLineAsync("start").ConfigureAwait(false);
            Assert.AreEqual(
                "ready",
                await root.StandardOutput.ReadLineAsync(deadline.Token).ConfigureAwait(false)
            );
            await root
                .StandardInput.WriteLineAsync(
                    "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\""
                        + ",\"params\":{\"protocolVersion\":\"2025-06-18\",\"ca"
                        + "pabilities\":{},\"clientInfo\":{\"name\":\"fixture\""
                        + ",\"version\":\"1\"}}}"
                )
                .ConfigureAwait(false);

            var initialize = await ReadReplyAsync(root, 1, deadline.Token).ConfigureAwait(false);
            Assert.IsNotNull(initialize["result"]?["serverInfo"]);
            var registered = run.Store.Read(db =>
                db.Rows(
                        """
                        SELECT parent_id, pid, start_ticks, boot_id, state FROM effect_scopes
                        WHERE scope_id = 'channel:worker1'
                        """
                    )
                    .Single()
            );
            Assert.AreEqual("runtime", registered["parent_id"]!.GetValue<string>());
            Assert.AreEqual("Active", registered["state"]!.GetValue<string>());
            Assert.AreEqual(ProcessIdentity.BootId, registered["boot_id"]?.GetValue<string>());
            var helperPid = registered["pid"]!.GetValue<long>();
            Assert.AreNotEqual((long)runtimePid, helperPid);
            using var helper = Process.GetProcessById((int)helperPid);
            Assert.AreEqual(
                ProcessIdentity.StartTicks(helper),
                registered["start_ticks"]!.GetValue<long>()
            );

            await root
                .StandardInput.WriteLineAsync(
                    """
                    {"jsonrpc":"2.0","method":"notifications/initialized"}
                    """
                )
                .ConfigureAwait(false);
            await root
                .StandardInput.WriteLineAsync(
                    """
                    {"jsonrpc":"2.0","id":2,"method":"tools/list"}
                    """
                )
                .ConfigureAwait(false);
            var catalog = await ReadReplyAsync(root, 2, deadline.Token).ConfigureAwait(false);
            CollectionAssert.AreEquivalent(
                ExpectedToolNames,
                catalog["result"]!["tools"]!
                    .AsArray()
                    .Select(tool => tool!["name"]!.GetValue<string>())
                    .ToArray()
            );

            run.Store.Write(db =>
            {
                db.Execute(
                    "UPDATE session_meters SET exec_state = 'Running' WHERE session_id = 'fixture'"
                );
                db.Execute("UPDATE peers SET turn_snap = 0 WHERE peer = 'worker1'");
            });
            await root
                .StandardInput.WriteLineAsync(
                    "{\"jsonrpc\":\"2.0\",\"id\":3,\"method\":\"tools/call\""
                        + ",\"params\":{\"name\":\"task_mutate\",\"arguments\":{"
                        + "\"action\":\"create\",\"title\":\"Active helper task"
                        + "\"}}}"
                )
                .ConfigureAwait(false);
            var accepted = await ReadReplyAsync(root, 3, deadline.Token).ConfigureAwait(false);
            Assert.IsFalse(accepted["result"]?["isError"]?.GetValue<bool>() ?? false);
            Assert.AreEqual(
                "worker1",
                fixture.Scalar("SELECT author FROM tasks WHERE title = 'Active helper task'")
            );

            await ObserveForwardAsync(root, run, deadline.Token).ConfigureAwait(false);
            run.Store.Write(CausalLog.FenceAll);
            await root
                .StandardInput.WriteLineAsync(
                    "{\"jsonrpc\":\"2.0\",\"id\":4,\"method\":\"tools/call\""
                        + ",\"params\":{\"name\":\"task_mutate\",\"arguments\":{"
                        + "\"action\":\"create\",\"title\":\"Fenced helper task"
                        + "\"}}}"
                )
                .ConfigureAwait(false);
            var rejected = await ReadReplyAsync(root, 4, deadline.Token).ConfigureAwait(false);
            Assert.IsTrue(
                rejected["result"]?["isError"]?.GetValue<bool>() == true
                    || rejected["error"] is not null
            );
            Assert.AreEqual(
                0L,
                fixture.Scalar("SELECT COUNT(*) FROM tasks WHERE title = 'Fenced helper task'")
            );
            root.StandardInput.Close();
            await root.WaitForExitAsync(deadline.Token).ConfigureAwait(false);
            Assert.AreEqual(0, root.ExitCode, await diagnostics.ConfigureAwait(false));
            await EffectScopes.RecoverAsync(run, deadline.Token).ConfigureAwait(false);
            Assert.AreEqual(
                0L,
                fixture.Scalar("SELECT COUNT(*) FROM effect_scopes WHERE state <> 'Stopped'")
            );
        }
        finally
        {
            if (!root.HasExited)
            {
                root.Kill(entireProcessTree: true);
                await root.WaitForExitAsync().ConfigureAwait(false);
            }
        }
    }

    private static async Task ObserveForwardAsync(
        Process root,
        RunContext run,
        CancellationToken token
    )
    {
        // A local execution of the same tool cannot supply this wire observation.
        using var address = LocalPipeName.Coordinator(run);
        await using var server = new NamedPipeServerStream(
            address.Name,
            PipeDirection.InOut,
            1,
            PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
        await root
            .StandardInput.WriteLineAsync(
                """{"jsonrpc":"2.0","id":5,"method":"tools/call","params":"""
                    + """{"name":"proposal_mutate","arguments":{"action":"open","title":"Forward"}}}"""
            )
            .ConfigureAwait(false);
        await server.WaitForConnectionAsync(token).ConfigureAwait(false);
        using var reader = new StreamReader(server, Encoding.UTF8, leaveOpen: true);
        var line = await reader.ReadLineAsync(token).ConfigureAwait(false);
        Assert.IsNotNull(line);
        Assert.IsTrue(
            JsonNode.DeepEquals(
                JsonNode.Parse("""
                    {"actor":"worker1","channel":1,"name":"proposal_mutate",
                     "input":{"action":"open","title":"Forward"}}
                    """),
                JsonNode.Parse(line)
            )
        );
        var rejection = Encoding.UTF8.GetBytes(
            """{"ok":false,"code":"stale","message":"Rejected by probe.","data":{}}""" + "\n"
        );
        await server.WriteAsync(rejection, token).ConfigureAwait(false);
        var result = (await ReadReplyAsync(root, 5, token).ConfigureAwait(false))["result"]!;
        Assert.IsTrue(result["isError"]!.GetValue<bool>());
        var reply = JsonNode.Parse(result["content"]![0]!["text"]!.GetValue<string>())!;
        Assert.AreEqual("stale", reply["code"]!.GetValue<string>());
        Assert.AreEqual("Rejected by probe.", reply["message"]!.GetValue<string>());
    }

    private static async Task<JsonNode> ReadReplyAsync(
        Process process,
        int id,
        CancellationToken token
    )
    {
        var line = await process.StandardOutput.ReadLineAsync(token).ConfigureAwait(false)
            ?? throw new InvalidDataException("MCP exited without returning a response.");
        var reply = JsonNode.Parse(line)
            ?? throw new InvalidDataException("MCP returned a null response.");
        Assert.AreEqual(id, reply["id"]!.GetValue<int>());
        return reply;
    }

    private static ProcessStartInfo RuntimeStart(string state)
    {
        var cli = typeof(Application).Assembly.Location;
        var start = new ProcessStartInfo(OperatingSystem.IsWindows() ? "powershell.exe" : "setsid")
        {
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
        };

        if (OperatingSystem.IsWindows())
        {
            static string Quote(string value) =>
                "'" + value.Replace("'", "''", StringComparison.Ordinal) + "'";
            var script = $"""
                [Console]::Out.WriteLine($PID)
                [void] [Console]::In.ReadLine()
                [Console]::Out.WriteLine('ready')
                & dotnet {Quote(cli)} mcp --state {Quote(state)} --actor worker1 --channel 1
                exit $LASTEXITCODE
                """;
            foreach (
                var argument in new[]
                {
                    "-NoProfile",
                    "-NonInteractive",
                    "-EncodedCommand",
                    Convert.ToBase64String(Encoding.Unicode.GetBytes(script)),
                }
            )
            {
                start.ArgumentList.Add(argument);
            }
        }
        else
        {
            foreach (
                var argument in new[]
                {
                    "--wait",
                    "sh",
                    "-c",
                    """printf '%s\n' "$$"; read -r ready; printf 'ready\n'; """
                        + """dotnet "$1" mcp --state "$2" --actor worker1 --channel 1; """
                        + """result=$?; exit "$result" """,
                    "mcp-fixture",
                    cli,
                    state,
                }
            )
            {
                start.ArgumentList.Add(argument);
            }
        }

        return start;
    }
}
