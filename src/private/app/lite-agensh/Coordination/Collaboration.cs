using System.Text.Json.Nodes;

namespace LiteAgensh;

internal sealed class Collaboration(RunContext run)
{
    private readonly TeamBoard board = new(run);
    private readonly Proposals proposals = new(run, new GitWorkspace(run.Config.RepositoryPath));

    internal JsonObject Call(string actor, long? channel, string name, JsonObject input)
    {
        ToolDescription.Validate(name, input);
        bool write =
            name is "task_mutate" or "context_publish" or "proposal_mutate" or "message_post";
        using var snapshot = proposals.Prepare(actor, name, input);
        JsonObject Execute(Db db)
        {
            if (!string.IsNullOrEmpty(db.Meta("cleanup_intent")))
                throw new RunError("unavailable", "Run cleanup has started.");
            if (channel is { } token)
            {
                long expected = db.Number(
                    "SELECT chan_token FROM peers WHERE peer=$1 AND turn_snap>=0",
                    actor
                );
                if (!Transitions.CanDeliver(expected > 0, expected, token))
                    throw new RunError("stale", "This helper has no active turn.");
            }
            else
            {
                if (actor != "owner")
                    throw new RunError("stale", "Missing peer channel.");
                if (
                    write
                    && db.Text("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1")
                        is not ("Open" or "Draining")
                )
                    throw new RunError("unavailable", "Owner writes require an active epoch.");
            }
            var result = name switch
            {
                "org_status" => board.Organization(db),
                "task_mutate" => board.MutateTask(db, actor, input),
                "task_query" => board.TaskQuery(db, input),
                "message_post" => board.Post(db, actor, input),
                "message_query" => TeamBoard.Messages(db, actor, input),
                "context_publish" => board.Publish(db, actor, input),
                "context_query" => board.Context(db, input),
                "proposal_mutate" => proposals.Mutate(db, actor, input, snapshot),
                "proposal_query" => Proposals.Query(db, input, snapshot),
                _ => throw new RunError("invalid", "Unknown collaboration tool."),
            };
            return new()
            {
                ["result"] = result,
                ["immediate"] = channel.HasValue ? CausalLog.Immediate(db, actor) : new JsonArray(),
            };
        }
        return write || channel.HasValue ? run.Store.Write(Execute) : run.Store.Read(Execute);
    }
}
