using System.Text.Json.Nodes;
using LiteAgensh;

var run = RunContext.Open(args[1]);
switch (args[0])
{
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
