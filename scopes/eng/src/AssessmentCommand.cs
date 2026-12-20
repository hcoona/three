using System.Text.Json;

namespace Eng;

// The host owns the private directory and the live request, not the verdict.
internal static class AssessmentCommand
{
    public static async Task<Result> RunAsync(Stream input)
    {
        try
        {
            var directory = Environment.GetEnvironmentVariable("CI_ASSESS_WORK");
            if (directory == null || !Path.IsPathFullyQualified(directory)
                || new DirectoryInfo(directory).LinkTarget != null
                || Path.GetFullPath(directory) != directory || directory == Environment.CurrentDirectory
                || directory.StartsWith(Environment.CurrentDirectory + "/", StringComparison.Ordinal))
            {
                throw new InvalidDataException("Expected a private assessment directory.");
            }
            var path = Path.Join(directory, "order.json");
            if (new FileInfo(path).LinkTarget != null)
            {
                throw new InvalidDataException("Linked assessment order.");
            }
            var binding = File.ReadAllBytes(path);
            var order = SnapshotJson.Decode<AssessmentOrder>(binding);
            Validate(order, directory);
            var receipt = Path.Join(directory, "decision.json");
            if (Path.Exists(receipt) || new FileInfo(receipt).LinkTarget != null)
            {
                throw new InvalidDataException("Occupied decision slot.");
            }
            using (File.Open(Path.Join(directory, "assess.started"), FileMode.CreateNew)) { }
            using var stream = new MemoryStream();
            await input.CopyToAsync(stream);
            var data = stream.ToArray();
            using var document = JsonDocument.Parse(data, new JsonDocumentOptions { AllowDuplicateProperties = false });
            if (!order.Request.Matches(document.RootElement.Field("request")))
            {
                throw new InvalidDataException("Evidence for a different request.");
            }
            var assessment = new Assessment(order, document.RootElement)
                .Decide(EvidenceJson.Digest(binding), EvidenceJson.Digest(data));
            var diagnostics = new List<Diagnostic>();
            if (assessment.Failures.Length != 0)
            {
                diagnostics.Add(new("checks-failed", "One or more current checks failed."));
            }
            if (!assessment.ScopeKnown || assessment.Gaps.Length != 0)
            {
                diagnostics.Add(new("evidence-incomplete", "Incomplete evidence for this request."));
            }
            var result = new Result([.. diagnostics], Assessment: assessment);
            using (var record = File.Open(receipt, FileMode.CreateNew))
            {
                record.Write(result.Serialize());
            }
            return result;
        }
        catch (Exception ex) when (ex is InvalidDataException or JsonException or InvalidOperationException)
        {
            return Result.Error(new("invalid-assessment", ex.Message));
        }
        catch (Exception ex) when (Paths.IsAccessError(ex))
        {
            return Result.Error(new("assessment-unavailable", ex.Message));
        }
    }

    private static void Validate(AssessmentOrder order, string directory)
    {
        var tool = typeof(AssessmentCommand).Assembly.Location;
        var request = order.Request;
        var length = request.Candidate.Length;
        bool Commit(string? hash) => hash?.Length == length && hash.All(char.IsAsciiHexDigitLower);
        if (order.Checkout != Environment.CurrentDirectory || order.Tool != tool
            || EvidenceJson.Digest(File.ReadAllBytes(tool)) != order.AssemblyHash
            || !Guid.TryParseExact(order.Invocation, "N", out _)
            || Path.GetFileName(directory) != "assessment-" + order.Invocation
            || string.IsNullOrWhiteSpace(request.Attempt) || length is not (40 or 64)
            || !Commit(request.Base) || !Commit(request.Head) || !Commit(request.Candidate)
            || !order.Commits.All(Commit) || order.Commits.Distinct().Count() != order.Commits.Length
            || order.Codes.Values.Any(c => c == null || c.Length == 0 || c.Distinct().Count() != c.Length))
        {
            throw new InvalidDataException("Invalid assessment subject or observation order.");
        }
    }
}
