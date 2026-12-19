using System.Text.Json;

namespace Eng;

internal delegate Task<ProcessOutput> ReadDocuments(string root, byte[] inventory);

internal sealed record DocumentFacts(string[] Problems, OwnerDocuments[] Documents, RecordLink[] Records);
internal sealed record OwnerDocuments(string Owner, Dictionary<string, string> Requirements,
    Dictionary<string, string> Criteria, Route[] Routes, Dictionary<string, string[]> Bases,
    Dictionary<string, string[]> References);

internal static class TraceReader
{
    // A trusted checkout supplies the same Markdown and native AST readers as
    // the fast hook. No bytecode from a different revision, site or PYTHONPATH.
    public static Task<ProcessOutput> ReadAsync(string root, byte[] inventory) =>
        ProcessRunner.ExchangeAsync(root, "python", inventory, "-E", "-S", "-B", "-X",
            $"pycache_prefix={Path.Join(Path.GetTempPath(), Path.GetRandomFileName())}",
            "-m", "repo.scripts", "check-acceptance", "--observe-files");

    internal static async Task<Result> VerifyAsync(string root, ScopeInfo[] scopes, IReadOnlySet<RepoPath> files,
        string? query, Func<string, Result> lookup, ReadDocuments read)
    {
        var focus = query == null ? null : lookup(query);
        if (focus != null && focus.Context?.Owner == null)
        {
            return focus.Diagnostics.Length > 0 ? new(focus.Diagnostics)
                : Result.Error(new("no-owner", "Trace requires an owned path.", focus.Context?.Path));
        }
        if (focus is { Diagnostics.Length: > 0 })
        {
            return new(focus.Diagnostics);
        }

        try
        {
            var request = JsonSerializer.SerializeToUtf8Bytes(new
            {
                owners = scopes.Select(s => new { root = s.Owner.Root, kinds = Traceability.Kinds(s) }),
                files = files.Select(p => p.Value).Order(StringComparer.Ordinal),
            });
            var response = await read(root, request);
            if (response.ExitCode != 0)
            {
                var cause = response.ExitCode is int code ? $"exited with {code}" : "did not complete";
                return Unavailable($"Declaration reader {cause}. {response.Error}".TrimEnd());
            }

            var facts = SnapshotJson.Decode<DocumentFacts>(response.Output);
            if (facts.Problems.Length != 0)
            {
                if (facts.Problems.Any(string.IsNullOrWhiteSpace) || facts.Documents.Length + facts.Records.Length != 0)
                {
                    return Unavailable("Invalid declaration diagnostics.");
                }
                return new(facts.Problems.Select(p => new Diagnostic("invalid-trace", p)).ToArray());
            }

            var owners = new Dictionary<string, string>(StringComparer.Ordinal);
            string OwnerAt(string path)
            {
                if (owners.TryGetValue(path, out var known))
                {
                    return known;
                }
                if (!files.Contains(new(path)))
                {
                    throw new JsonException($"Unknown file in declaration: {path}");
                }
                var result = lookup(Path.Join(root, path));
                if (result.Diagnostics.Length > 0)
                {
                    throw new TraceProblem(result.Diagnostics);
                }
                if (result.Context?.Owner is not { } owner || result.Context.Path != path)
                {
                    throw new InvalidDataException($"Expected an owned checkout file at '{path}'.");
                }
                return owners[path] = owner.Root;
            }

            var trace = new Traceability(scopes, files, OwnerAt).Resolve(facts, focus?.Context);
            // Attach unprojected observations from this invocation, not a later
            // reconstruction from the guide or evidence-owner fields.
            if (focus == null)
            {
                trace = trace with { Observations = new(scopes, owners) };
            }
            return new([], focus?.Context, Trace: trace);
        }
        catch (TraceProblem error)
        {
            return new(error.Findings);
        }
        catch (InvalidDataException error)
        {
            return Result.Error(new("invalid-trace", error.Message));
        }
        catch (Exception error) when (error is JsonException || Paths.IsAccessError(error))
        {
            return Unavailable(error.Message);
        }
    }

    private static Result Unavailable(string message) =>
        Result.Error(new("trace-unavailable", message, "repo/scripts/trace_input.py"));

    private sealed class TraceProblem(Diagnostic[] findings) : Exception
    {
        public Diagnostic[] Findings => findings;
    }
}
