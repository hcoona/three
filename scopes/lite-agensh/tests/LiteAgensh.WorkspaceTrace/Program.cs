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
    case "stop":
        // The checker pauses the in-flight Git command while the controller
        // enters settlement. Use the actual epoch transaction and cohort fence.
        run.Store.Write(db => EpochState.Stop(db, "Paused"));
        break;
    case "evaluate":
        using (run.AcquireController())
        {
            var epoch = run.Store.Read(EpochState.Current).Epoch;
            var evaluator = new WorkspaceIntegrator(
                run,
                new GitWorkspace(run.Config.RepositoryPath),
                new VerificationRunnerFactory(run)
            );
            await evaluator.EvaluateAsync(epoch, 1, CancellationToken.None).ConfigureAwait(false);
        }
        break;
    default:
        throw new ArgumentException("Unknown trace driver operation.");
}
