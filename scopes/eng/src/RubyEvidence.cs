using System.Text.Json;

namespace Eng;

internal sealed partial class Assessment
{
    private readonly HashSet<string> rubyWitnesses = [];

    private static bool MatchesListing(JsonElement launch, JsonElement report, JsonElement session)
    {
        var version = launch.Field("rspec").Text();
        if (!RubyExecution.Supported(version) || session.Field("rspec").Text() != version
            || report.Field("version").Text() != version || report.Field("complete").ValueKind != JsonValueKind.True)
        {
            return false;
        }
        var expected = new Dictionary<string, JsonElement>();
        foreach (var item in launch.Field("examples").Items())
        {
            if (!expected.TryAdd(item.Field("id").Text(), item))
            {
                return false;
            }
        }
        if (expected.Count == 0)
        {
            return false;
        }
        foreach (var item in report.Field("examples").Items())
        {
            if (!expected.Remove(item.Field("id").Text(), out var row) || !JsonElement.DeepEquals(row, item))
            {
                return false;
            }
        }
        return expected.Count == 0;
    }

    // At closure, compare the submitted native data with the already admitted
    // scope view, selection, and current delivery. Never evaluate the gemspec.
    private void RubySuites()
    {
        var scopes = evidence.Field("trace").Field("observations").Field("scopes");
        var runtime = evidence.Field("tools").Field("ruby").Text();
        var tickets = new HashSet<string>();
        foreach (var path in evidence.Field("plan").Field("inputs").Field("rubyProjects").Names())
        {
            var suite = "ruby " + path;
            var project = new RepoPath(path);
            var member = project.Parent.Value;
            var owners = scopes.Items().Where(s => s.Field("owner").Field("root").Text() == member).ToArray();
            var record = evidence.Field("rubyExecutions").Field(suite);
            var launch = record.Field("order");
            var session = record.Field("session");
            var token = launch.Field("invocation").Text();
            var root = launch.Field("checkout").Text();
            var ruby = launch.Field("ruby");
            var bundle = launch.Field("bundle");
            var version = bundle.Field("version").Text();
            var lint = inputs.Field(suite + " style");
            var targets = lint.Names().Select(file => "./" + file).ToHashSet();
            var check = Check(suite).Gaps;
            if (!lint.NonemptyNames() || !lint.SameSet(inputs.Field(suite + " style observed"))
                || !lint.Names().Contains(project.Name) || !lint.Names().Contains("Gemfile")
                || launch.Field("examples").Items().Any(row => !targets.Contains(row.Field("file").Text())))
            {
                Check(suite + " style").Gaps.Add(suite + " style inputs");
            }
            if (owners is not [var owner] || owner.Field("owner").Field("kind").Text() != "component"
                || owner.Field("owner").Field("primaryProject").Text() != project.Name
                || owner.Field("tests").Text() != member + "/tests"
                || string.IsNullOrWhiteSpace(session.Field("name").Text())
                || owner.Field("owner").Field("id").Text() != session.Field("name").Text())
            {
                Unknown(suite + " project");
                check.Add(suite + " identity");
            }
            if (!Completed(suite, record, true) || !Current(launch)
                || inputs.Field(suite + " order").Names() is not [var seal] || !launch.Sealed(seal)
                || !Guid.TryParseExact(token, "N", out _) || !tickets.Add(token)
                || !Path.IsPathFullyQualified(root) || Path.GetFileName(root) != "checkout-" + token
                || launch.Field("project").Text() != path || !launch.Field("projectHash").IsDigest()
                || !launch.Field("lockHash").IsDigest() || !launch.Field("listingHash").IsDigest()
                || !ProgramIdentity(ruby) || !ProgramIdentity(bundle) || ruby.Field("version").Text() != runtime
                || session.Field("project").Text() != Path.Join(root, path)
                || session.Field("gemfile").Text() != Path.Join(root, member, "Gemfile")
                || session.Field("ruby").Text() != runtime || session.Field("bundler").Text() != version
                || session.Field("locked").Text() != version || session.Field("invocation").Text() != token
                || !MatchesListing(launch, record.Field("report"), session)
                || string.IsNullOrWhiteSpace(session.Field("standard").Text())
                || session.Field("frozen").ValueKind != JsonValueKind.True
                || session.Field("unfiltered").ValueKind != JsonValueKind.True
                || !session.Field("cases").SameSet(selected.Field(suite))
                || record.Field("receipt").Field("outputHash").Text() != record.Field("observedHash").Text()
                || !record.Field("receipt").Field("command").Names().SequenceEqual(
                    RubyExecution.Command(root, ruby.Field("path").Text(), bundle.Field("path").Text(), version)))
            {
                check.Add(suite + " execution");
            }
            else if (check.Count == 0)
            {
                rubyWitnesses.Add(suite);
            }
        }
    }

    private bool RubyCheck(JsonElement links, string file, string witness)
    {
        if (links.Keys().Count != 1)
        {
            return false;
        }
        var suite = links.Keys().Single();
        if (!rubyWitnesses.Contains(suite) || !plan.Suites.Contains(suite))
        {
            return false;
        }
        var member = new RepoPath(suite[5..]).Parent;
        var record = evidence.Field("rubyExecutions").Field(suite);
        var matches = record.Field("report").Field("examples").Items().Where(row =>
            row.Field("file").Text() is { Length: > 2 } relative && relative.StartsWith("./tests/", StringComparison.Ordinal)
            && member.Join(relative[2..]).Value == file
            && row.Field("description").Text() == witness).Select(row => row.Field("id").Text()).ToArray();
        return matches is [var item] && links.Field(suite).SameSet(matches) && Observed(suite, item);
    }
}
