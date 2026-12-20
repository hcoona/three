using System.Text.Json;

namespace Eng;

// Only these two operations speak a host protocol. A successful response
// means the event was handled, not that verification or review succeeded.
internal sealed record AgentHook(string Host, string Session, string Turn, bool Fresh, bool Eligible)
{
    private sealed record Anchor(string Base, string Initial, string Seal);

    private static AgentHook Decode(JsonElement message, bool start)
    {
        var fields = message.Keys();
        var name = start ? "SessionStart" : "Stop";
        var cwd = message.Field("cwd").Text();
        if (cwd.Length == 0 || Path.TrimEndingDirectorySeparator(cwd) != Environment.CurrentDirectory
            || fields.Count(k => k is "sessionId" or "session_id" or "conversationId") != 1)
        {
            throw new InvalidDataException("Ambiguous session or working directory.");
        }

        static string Id(JsonElement value) =>
            value.Text() is { Length: <= 256 } text && !string.IsNullOrWhiteSpace(text) && !text.Any(char.IsControl)
                ? text : throw new InvalidDataException("Missing session identity.");

        // Recognize one deployed dialect. Do not accept a first stop
        // with another host's cancellation or continuation indicators.
        var conversation = fields.Contains("conversationId");
        var codex = fields.Contains("session_id");
        var main = !fields.Overlaps(["agentId", "agent_id", "parentAgentId", "parent_agent_id",
            "agentType", "agent_type", "agent_transcript_path"]);
        if (fields.Overlaps(["stop_reason", "stopHookActive", "turnId"])
            || ((!start || conversation) && fields.Contains("source"))
            || ((start || !conversation) && fields.Overlaps(["terminationReason", "fullyIdle",
                "executionNum", "continuationActive"]))
            || ((start || conversation) && fields.Contains("stop_hook_active"))
            || ((start || codex || conversation) && fields.Contains("stopReason"))
            || ((start || !codex) && fields.Contains("turn_id"))
            || (!conversation && fields.Contains("rootConversationId")))
        {
            throw new InvalidDataException("Conflicting lifecycle indicators.");
        }
        var source = message.Field("source").Text();
        if (conversation)
        {
            var key = Id(message.Field("conversationId"));
            if (message.Field("hookEventName").Text() != name || fields.Contains("hook_event_name"))
                throw new InvalidDataException("Wrong conversation event.");
            var parent = Id(message.Field("rootConversationId"));
            var idle = message.Field("terminationReason").Text() == "NO_TOOL_CALL"
                && message.Field("fullyIdle").ValueKind == JsonValueKind.True
                && message.Field("executionNum").Number() == 0
                && message.Field("continuationActive").ValueKind == JsonValueKind.False;
            return new("agy", key, "", true, main && key == parent && (start || idle));
        }

        var session = Id(message.Field(codex ? "session_id" : "sessionId"));
        if (fields.Contains("hookEventName") ||
            (codex ? message.Field("hook_event_name").Text() != name : fields.Contains("hook_event_name")))
        {
            throw new InvalidDataException("Wrong session event.");
        }
        var host = codex ? "codex" : "copilot";
        if (start)
        {
            if (source is not ("new" or "startup" or "clear" or "fork" or "resume" or "compact"))
                throw new InvalidDataException("Unknown start event.");
            return new(host, session, "", source is not ("resume" or "compact"), main);
        }

        var active = message.Field("stop_hook_active").GetBoolean();
        var ordinary = codex || message.Field("stopReason").Text() == "end_turn";
        return new(host, session, codex ? Id(message.Field("turn_id")) : "", false, main && ordinary && !active);
    }

    public static async Task<int> RunAsync(bool start)
    {
        try
        {
            using var input = Console.OpenStandardInput();
            var bytes = new byte[1024 * 1024 + 1];
            var length = await input.ReadAtLeastAsync(bytes, bytes.Length, throwOnEndOfStream: false);
            if (length == bytes.Length) throw new InvalidDataException("Oversized event.");
            using var doc = JsonDocument.Parse(bytes.AsMemory(0, length),
                new JsonDocumentOptions { AllowDuplicateProperties = false });
            var hook = Decode(doc.RootElement, start);
            string? reason = null;
            if (hook.Eligible)
            {
                var (root, git) = await AgentStatus.OpenAsync();
                var key = AgentFiles.Key(root, hook.Host, hook.Session);
                var cache = Environment.GetEnvironmentVariable("XDG_CACHE_HOME")
                    ?? Path.Join(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".cache");
                var directory = Path.Join(cache, "eng-feedback", key);
                AgentFiles.CheckDirectory(root, directory, create: true);
                var origin = Path.Join(directory, "origin.json");
                if (start)
                {
                    if (hook.Fresh && !File.Exists(origin)) await StartAsync(git, origin, key);
                }
                else
                {
                    reason = await hook.StopAsync(root, git, directory, origin, key);
                }
            }

            var agy = hook.Host == "agy";
            Console.WriteLine(reason != null
                ? JsonSerializer.Serialize(new { decision = agy ? "continue" : "block", reason })
                : !start && agy ? """{"decision":"allow"}""" : "{}");
            return 0;
        }
        catch (Exception ex) when (AgentFiles.Unavailable(ex))
        {
            Console.Error.WriteLine("Agent feedback unavailable. Check the session and run eng agent status manually.");
            Console.WriteLine("{}");
            return 1;
        }
    }

    private static string? ExplicitBase => Environment.GetEnvironmentVariable("ENG_AGENT_BASE");
    private static string Seal(string key, string basis, string initial) =>
        AgentFiles.Key(key, basis, initial, ExplicitBase ?? "");

    private static async Task StartAsync(GitChanges git, string origin, string key)
    {
        var work = await git.ObserveAsync();
        var basis = ExplicitBase ?? work.Head;
        if (basis != await git.Pin(basis)) throw new InvalidDataException("Expected a pinned base.");
        var anchor = new Anchor(basis, work.Stamp, Seal(key, basis, work.Stamp));
        using var file = File.Open(origin, FileMode.CreateNew, FileAccess.Write);
        file.Write(JsonSerializer.SerializeToUtf8Bytes(anchor,
            new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase }));
    }

    private static bool Reserve(string path)
    {
        try
        {
            using var file = File.Open(path, FileMode.CreateNew, FileAccess.Write);
            return true;
        }
        catch (IOException) when (File.Exists(path))
        {
            return false;
        }
    }

    internal async Task<string?> StopAsync(string root, GitChanges git, string directory, string origin, string key)
    {
        var turn = Turn.Length == 0 ? null : Path.Join(directory, "turn-" + AgentFiles.Key(Turn));
        if (File.Exists(turn)) return null;

        const string unknown = "Cannot confirm the session baseline or evidence. Check the agreed base manually.";
        var explanation = unknown;
        var marker = Path.Join(directory, "unknown");
        try
        {
            var anchor = SnapshotJson.Decode<Anchor>(AgentFiles.Read(origin));
            var basis = anchor.Base;
            if (anchor.Seal != Seal(key, basis, anchor.Initial) || basis.Length is not (40 or 64)
                || !basis.All(char.IsAsciiHexDigitLower))
            {
                throw new InvalidDataException("Different session anchor.");
            }

            var work = await git.ObserveAsync();
            var folder = Environment.GetEnvironmentVariable(AgentStatus.Handoff);
            if (folder == null && (ExplicitBase == null ? work.Stamp == anchor.Initial
                    : work.Head == basis && !work.Dirty))
            {
                return null;
            }

            var packet = AgentEvidence.Read(root, folder);
            var stamp = AgentFiles.Key(work.Stamp, packet?.Key ?? "");
            var changed = Path.Join(directory, "seen-" + stamp);
            if (File.Exists(changed)) return null;
            // No handoff is already enough to establish missing evidence.
            // Do not pay for Pkl and full planning on every client event.
            var detail = "No job or independent review supplied.";
            if (packet != null)
            {
                var result = await AgentStatus.InspectAsync(root, git, basis, work, folder, packet);
                if (result.Completion is not { } info) throw new InvalidDataException("Unknown scope.");
                if (info.State == "recorded") return null;
                var summary = info.Job is { State: "matched", Failures: { } failed, Gaps: { } gaps }
                    ? $"failures: {failed.Length}; gaps: {gaps.Length}" : "outcome not observed";
                detail = $"Job: {info.Job.State}; {summary}; review: {info.Review.State}.";
            }
            marker = changed;
            explanation = $"{detail} Inspect: mise run --quiet --raw eng -- agent status --base {basis}.";
        }
        catch (Exception ex) when (AgentFiles.Unavailable(ex))
        {
            // One bounded uncertainty reminder, never a replacement anchor.
        }

        // These are delivery budgets, not cached decisions. On interruption
        // we may lose a prompt, not the authority of a check or review.
        if (File.Exists(marker) || (turn != null && !Reserve(turn)) || !Reserve(marker)) return null;
        return "ENG-STOP: " + explanation
            + " Before claiming completion, account for current checks, manual work and independent review."
            + " Stay within the original request. Do not commit, publish, retry a submitted job or grant approval"
            + " on this prompt. Report actual evidence and explicit incomplete work if blocked.";
    }
}
