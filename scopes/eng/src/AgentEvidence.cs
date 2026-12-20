using System.Text;
using System.Text.Json;

namespace Eng;

internal sealed record JobReference(string State, AssessmentRequest? Request = null, string? Sha256 = null,
    int? Exit = null, bool? ScopeKnown = null, bool? Passed = null, string[]? Failures = null, string[]? Gaps = null,
    int? Processes = null, Dictionary<string, int>? Selections = null);

internal sealed record ReviewReference(string State, string? Reference = null);

// The caller selects the attempt BEFORE execution and observes publication
// separately. A directory has four fixed slots, never executable paths.
internal sealed record AgentEvidence(byte[]? Request, byte[]? Report, byte[]? Delivery, byte[]? Review)
{
    private sealed record Publication(string Sha256, int Exit);
    private sealed record ReviewNote(string Base, string Head, string ReportSha256, string Outcome, string Reference);
    private sealed record Receipt(bool Admitted, int Exit, AssessmentOrder Order, AttemptDecision Decision);

    public static AgentEvidence? Read(string root, string? directory)
    {
        if (directory == null) return null;
        try
        {
            AgentFiles.CheckDirectory(root, directory);
        }
        catch (Exception ex) when (AgentFiles.Unavailable(ex))
        {
            return new([], [], [], []);
        }

        byte[]? ReadFile(string name, int limit = 65536)
        {
            try
            {
                return AgentFiles.Read(Path.Join(directory, name + ".json"), limit);
            }
            catch (FileNotFoundException)
            {
                return null;
            }
            catch (Exception ex) when (AgentFiles.Unavailable(ex))
            {
                return [];
            }
        }

        return new(ReadFile("request"), ReadFile("report", 32 * 1024 * 1024),
            ReadFile("delivery"), ReadFile("review"));
    }

    private static string Stamp(byte[]? bytes) => bytes == null ? "-" : EvidenceJson.Digest(bytes);
    public string Key => AgentFiles.Key(Stamp(Request), Stamp(Report), Stamp(Delivery), Stamp(Review));

    // The normalized job publishes the original JSON values plus these
    // three fields. Do not reserialize nested values (including escapes).
    private static string BodyHash(JsonElement report)
    {
        var fields = report.Fields().Where(p => p.Key is not ("failures" or "gaps" or "assessment"))
            .Select(p => JsonSerializer.Serialize(p.Key) + ":" + p.Value.GetRawText());
        return EvidenceJson.Digest(Encoding.UTF8.GetBytes("{" + string.Join(",", fields) + "}"));
    }

    private static void Require(bool condition)
    {
        if (!condition) throw new InvalidDataException("Inconsistent job publication.");
    }

    // Verify the delivery, not the native observations. The job's single
    // assessment already decided which processes, cases and links count.
    private static Receipt Published(JsonElement report, int exit)
    {
        var record = report.Field("assessment");
        var receipt = SnapshotJson.Decode<Receipt>(Encoding.UTF8.GetBytes(record.GetRawText()));
        var order = receipt.Order;
        var decision = receipt.Decision;
        Require(receipt.Admitted && exit == receipt.Exit && exit == (decision.Passed ? 0 : 1)
            && order.Request == decision.Request && order.Request.Matches(report.Field("request"))
            && Guid.TryParseExact(order.Invocation, "N", out _) && decision.Invocation == order.Invocation
            && record.Field("order").Sealed(decision.OrderHash) && decision.EvidenceHash == BodyHash(report)
            && report.Field("failures").SameSet(decision.Failures) && report.Field("gaps").SameSet(decision.Gaps)
            && (!decision.Passed || (decision.ScopeKnown && decision.Failures.Length == 0 && decision.Gaps.Length == 0))
            && (decision.Passed || decision.Failures.Length != 0 || decision.Gaps.Length != 0)
            && (decision.ScopeKnown || decision.Gaps.Length != 0));

        string[] fixedChecks = ["scope", "collection", "integrity", "bindings"];
        var summaries = decision.Checks;
        var names = fixedChecks.Concat(order.Codes.Keys).Concat(report.Field("selected").Keys())
            .Concat(report.Field("outcomes").Keys());
        static bool Labels(string[] values) => !values.Any(string.IsNullOrEmpty)
            && values.Distinct().Count() == values.Length;
        Require(names.All(summaries.ContainsKey)
            && summaries.Values.All(c => c != null && Labels(c.Failures) && Labels(c.Gaps))
            && decision.Failures.ToHashSet().SetEquals(summaries.Values.SelectMany(c => c.Failures))
            && decision.Gaps.ToHashSet().SetEquals(summaries.Values.SelectMany(c => c.Gaps)));

        // The driver seals its findings before the assessment. Dropping
        // one from every copy of a summary must not hide that observation.
        var upstream = report.Field("findings");
        var collection = summaries["collection"];
        Require(upstream.Keys().SetEquals(["failures", "gaps"])
            && upstream.Sealed(order.Sections.GetValueOrDefault("findings"))
            && upstream.Field("failures").SameSet(collection.Failures)
            && upstream.Field("gaps").SameSet(collection.Gaps));
        return receipt;
    }

    public async Task<JobReference> CorrelateAsync(GitChanges git, string basis, WorkState work, Result current)
    {
        try
        {
            var request = SnapshotJson.Decode<AssessmentRequest>(Request);
            var delivery = SnapshotJson.Decode<Publication>(Delivery);
            Require(Report is { Length: > 0 } && Report[^1] == '\n' && Stamp(Report) == delivery.Sha256);
            using var doc = JsonDocument.Parse(Report!, new JsonDocumentOptions { AllowDuplicateProperties = false });
            var data = doc.RootElement;
            var receipt = Published(data, delivery.Exit);
            var decision = receipt.Decision;
            if (request != decision.Request || !await git.CoversAsync(basis, work, receipt.Order)
                || !request.Matches(data.Field("impact").Field("subject"), merge: true)
                || !JsonElement.DeepEquals(data.Field("plan"), Result.Element(current.Plan))
                || !JsonElement.DeepEquals(data.Field("trace"), Result.Element(current.Trace)))
            {
                return new("stale");
            }
            var counts = data.Field("selected").Fields().ToDictionary(p => p.Key, p => p.Value.GetArrayLength());
            return new("matched", request, delivery.Sha256, delivery.Exit, decision.ScopeKnown, decision.Passed,
                decision.Failures, decision.Gaps, data.Field("exits").Keys().Count, counts);
        }
        catch (Exception ex) when (AgentFiles.Unavailable(ex))
        {
            return new("unavailable");
        }
    }

    public ReviewReference InspectReview(JobReference job)
    {
        if (job.Request == null) return new("unbound");
        if (Review == null) return new("missing");
        try
        {
            var note = SnapshotJson.Decode<ReviewNote>(Review);
            Require(note.Outcome is "reviewed" or "open" && !string.IsNullOrWhiteSpace(note.Reference)
                && note.Reference.Length <= 512 && !note.Reference.Any(char.IsControl));
            if (note.Base != job.Request.Base || note.Head != job.Request.Head || note.ReportSha256 != job.Sha256)
            {
                return new("stale");
            }
            return new(note.Outcome == "open" ? "open" : "referenced", note.Reference);
        }
        catch (Exception ex) when (AgentFiles.Unavailable(ex))
        {
            return new("unavailable");
        }
    }
}
