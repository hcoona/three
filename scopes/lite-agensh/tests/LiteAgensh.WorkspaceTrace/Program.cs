using System.Diagnostics;
using System.Text.Json.Nodes;
using LiteAgensh;

var run = RunContext.Open(args[1]);
switch (args[0])
{
    case "runtime-pipes":
        // The real runtime owner closes stdin as soon as launch returns.
        // Hold that same launch boundary open for a physical observation.
        using (run.AcquireController())
        using (var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(20)))
        {
            run.Store.Read(db =>
            {
                EpochState.RequireUsable(db);
                if (EpochState.Current(db).Phase != "Idle")
                    throw new InvalidOperationException("Expected an idle fixture.");
                return true;
            });
            var token = deadline.Token;
            var start = new ProcessStartInfo("/bin/cat")
            {
                WorkingDirectory = run.Config.StatePath,
            };
            await using var scope = await EffectScopes.LaunchAsync(run, "runtime", start, token);
            Console.WriteLine("ready");
            Console.Out.Flush();
            var release = await Task.Run(Console.ReadLine, CancellationToken.None).WaitAsync(token);
            if (release != "release")
                throw new InvalidOperationException("Missing pipe release.");

            await scope.StandardInput.WriteLineAsync("echo".AsMemory(), token);
            scope.StandardInput.Close();
            var echo = await scope.StandardOutput.ReadToEndAsync(token);
            await scope.WaitForExitAsync(token);
            if (scope.ExitCode != 0 || echo != "echo\n")
                throw new InvalidOperationException("Runtime echo failed.");
            Console.WriteLine("echoed");
        }
        break;
    case "admit":
        new EpochState(run).Activate();
        // Supply two active peer channels without starting paid SDK sessions.
        run.Store.Write(db => db.Execute("UPDATE peers SET chan_token=1, turn_snap=0"));
        break;
    case "proposal":
        new Collaboration(run).Call(
            args[2],
            1,
            "proposal_mutate",
            JsonNode.Parse(args[3])!.AsObject()
        );
        break;
    case "settling":
    case "evaluate":
        using (run.AcquireController())
        using (var lifetime = new CancellationTokenSource())
        {
            var epoch = run.Store.Read(EpochState.Current).Epoch;
            var evaluator = new WorkspaceIntegrator(
                run,
                new GitWorkspace(run.Config.RepositoryPath),
                new VerificationRunnerFactory(run)
            );
            var token = lifetime.Token;
            var evaluation = evaluator.EvaluateAsync(epoch, 1, token);
            if (args[0] == "settling")
            {
                // The proxy is holding the commit command at the wire.
                if (Console.ReadLine() != "stop")
                {
                    throw new InvalidOperationException("Missing stop request.");
                }

                run.Store.Write(db => EpochState.Stop(db, "Paused"));
                await lifetime.CancelAsync().ConfigureAwait(false);
                Console.WriteLine(token.IsCancellationRequested ? "cancelled" : "active");
            }

            await evaluation.ConfigureAwait(false);
        }
        break;
    default:
        throw new ArgumentException("Unknown trace driver operation.");
}
