using System.Net;
using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using WorkflowDelivery.Core;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class CloudsmithAptTests(TestContext context)
{
    private const string ServiceSlug = "fixture-apt-publisher";
    private const string WorkflowRef = "hcoona/three/.github/workflows/" +
        "workflow-delivery-v3-cloudsmith-apt-release.yml@refs/heads/main";
    private static readonly byte[] Original = [1, 2, 3];
    private static readonly string[] PortableRids =
        ["linux-x64", "linux-arm64", "win-x64", "osx-x64", "osx-arm64"];
    private static readonly string[] PreviewVersions =
        ["1.2.0~beta.3-1+trixie", "1.2.0~beta.3-1+noble", "1.2.0~beta.3-1+resolute"];
    private static readonly string[] IdentityRequests =
        ["/id", "/openid/hcoona/", "/v1/user/self/"];
    private static readonly ReleaseSubject Subject = new(new string('a', 40), "refs/heads/main",
        "cf-ddns-updater", "src/public/app/cf-ddns-updater/workflow-delivery.release-unit.yml",
        "official", "cloudsmith-apt", false);
    private static readonly ReleaseFile Debian = CloudsmithAptRepository.Suites[0].Package("1.1.0")
        with
    { Size = Original.Length, Sha256 = Convert.ToHexStringLower(SHA256.HashData(Original)) };

    [TestMethod]
    public void AptRecipeKeepsThePortableAssetRosterAndSuiteSpecificVersions()
    {
        var unit = CloudsmithAptPreparation.Admit(Subject);
        CollectionAssert.AreEqual(PortableRids, unit.DeclaredPortableRids);
        string[] versions = [.. CloudsmithAptRepository.Suites.Select(suite =>
            suite.Package("1.2.0-beta.3").Version)];
        CollectionAssert.AreEqual(PreviewVersions, versions);
        Assert.AreEqual("1.2.0-beta.3", CloudsmithAptPreparation.RequireVersion(
            Subject with { DryRun = true }, "1.2.0-beta.3"));
        Assert.ThrowsExactly<InvalidDataException>(() => CloudsmithAptPreparation.RequireVersion(
            Subject, "1.2.0-beta.3"));
        Assert.ThrowsExactly<InvalidDataException>(() => CloudsmithAptPreparation.Admit(
            Subject with { SelectedRef = "refs/heads/topic" }));
        Assert.ThrowsExactly<InvalidDataException>(() => CloudsmithAptPreparation.Admit(
            Subject with { Channel = "buddy", DryRun = true }));
    }

    [TestMethod]
    [DataRow("missing", "Absent", 1)]
    [DataRow("exact", "Exact", 2)]
    [DataRow("bytes", "Conflict", 2)]
    [DataRow("checksum", "Conflict", 1)]
    [DataRow("outside-pool", "Unknown", 1)]
    [DataRow("malformed", "Unknown", 1)]
    public async Task PublicObservationRequiresTheExactCoordinateAndOriginal(string scenario,
        string expectedState, int calls)
    {
        var expected = Enum.Parse<ReleaseFileState>(expectedState);
        string checksum = scenario == "checksum" ? new string('0', 64) : Debian.Sha256;
        string filename = scenario == "outside-pool"
            ? "pool/../../../other/file" : "pool/vendor/one.deb";
        string index = scenario switch
        {
            "missing" => "",
            "malformed" => "Package: cf-ddns-updater\nArchitecture: amd64\n",
            _ => $"Package: cf-ddns-updater\nVersion: {Debian.Version}\nArchitecture: amd64\n" +
                $"Size: {Debian.Size}\nSHA256: {checksum}\nFilename: {filename}\n",
        };
        using var handler = new ScriptedHttpHandler((_, step) => step == 0
            ? Reply(HttpStatusCode.OK, index)
            : new(HttpStatusCode.OK)
            {
                Content = new ByteArrayContent(scenario == "bytes" ? [3, 2, 1] : Original),
            });
        using var client = new HttpClient(handler);

        ReleaseObservationResult observed = await new CloudsmithAptObservation(client)
            .ObserveAsync(Subject, [Debian], context.CancellationToken);

        ReleaseFileObservation file = Assert.ContainsSingle(observed.Observation.Files);
        Assert.AreEqual(expected, file.State);
        Assert.AreEqual(expected == ReleaseFileState.Exact ? Debian.Sha256 : null, file.Sha256);
        Assert.HasCount(calls, handler.Requests);
        Assert.AreEqual("/public/hcoona/one/deb/debian/dists/trixie/main/binary-amd64/Packages",
            handler.Requests[0].Uri.AbsolutePath);
        Assert.IsTrue(handler.Requests.All(request => request.Method == HttpMethod.Get &&
            request.Headers.Authorization is null && !request.Headers.Contains("X-Api-Key")));
    }

    [TestMethod]
    public void LiveReviewSummarizesOnlyMissingCoordinatesAsUploads()
    {
        ReleaseFile[] files = [.. CloudsmithAptRepository.Suites.Select(suite =>
            suite.Package("1.1.0") with { Size = Debian.Size, Sha256 = Debian.Sha256 })];
        string[] needed = CloudsmithAptPreparation.Required;
        var preparation = new ReleasePreparationResult(new(Subject, files, needed,
            [.. needed.Select(check => new ReleaseCheck(check, ReleaseCheckStatus.Passed))]),
            new() { ["SemVer2"] = "1.1.0" }, [], []);
        string index = CloudsmithAptRepository.IndexCheck;
        var observation = new ReleaseObservationResult(new(Subject,
            [new(Debian.Output, Debian.Name, Debian.Version, ReleaseFileState.Exact,
                Debian.Size, Debian.Sha256), .. files.Skip(1).Select(file =>
                new ReleaseFileObservation(file.Output, file.Name, file.Version,
                    ReleaseFileState.Absent, null, null))],
            [index], [new(index, ReleaseCheckStatus.Passed)]), []);
        DirectoryInfo scratch = Directory.CreateTempSubdirectory("cloudsmith-apt-review-");
        try
        {
            Directory.CreateDirectory(Path.Combine(scratch.FullName, "prepared"));
            Directory.CreateDirectory(Path.Combine(scratch.FullName, "observation"));
            File.WriteAllText(Path.Combine(scratch.FullName, "prepared", "preparation.json"),
                JsonSerializer.Serialize(preparation,
                    TransferJson.Default.ReleasePreparationResult));
            File.WriteAllText(Path.Combine(scratch.FullName, "observation", "observation.json"),
                JsonSerializer.Serialize(observation,
                    TransferJson.Default.ReleaseObservationResult));
            Dictionary<string, string> env = EnvironmentVariables();
            env["RUNNER_TEMP"] = scratch.FullName;
            env["GITHUB_SHA"] = Subject.Revision;
            env["UNIT"] = Subject.Unit;
            env["DESTINATION"] = Subject.Destination;
            env["DRY_RUN"] = "false";
            env["GITHUB_OUTPUT"] = Path.Combine(scratch.FullName, "output");
            env["GITHUB_STEP_SUMMARY"] = Path.Combine(scratch.FullName, "summary");

            Assert.AreEqual(0, ReleaseJobInputs.Run(
                ["release", "job-inputs", "cloudsmith-apt", "state"], env.GetValueOrDefault));

            Assert.Contains("write-needed=true", File.ReadAllText(env["GITHUB_OUTPUT"]));
            string summary = File.ReadAllText(env["GITHUB_STEP_SUMMARY"]);
            Assert.Contains(Subject.Revision, summary);
            Assert.Contains("hcoona/one", summary);
            string[] listings = [.. summary.Split('\n').Where(line => line.StartsWith("- "))];
            Assert.HasCount(3, listings);
            Assert.Contains("debian/trixie", listings[0]);
            Assert.Contains("(Exact)", listings[0]);
            foreach (string listing in listings.Skip(1))
            {
                Assert.Contains("ubuntu/", listing);
                Assert.Contains(Debian.Sha256, listing);
                Assert.Contains("(upload planned)", listing);
            }
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    [TestMethod]
    public void IdentityCheckUsesOnlyTheApprovedWorkflowAndConfirmsTheServiceSlug()
    {
        using var handler = new ScriptedHttpHandler((_, step) => Reply(HttpStatusCode.OK,
            step switch
            {
                0 => """{"value":"fixture-github-jwt"}""",
                1 => """{"token":"fixture-cloudsmith-jwt"}""",
                _ => """{"authenticated":true,"slug":"fixture-apt-publisher"}""",
            }), captureBody: true);
        Dictionary<string, string> env = EnvironmentVariables();
        using var output = new StringWriter();
        var overrides = new ReleaseCliOverrides(HttpClientFactory: () => new(handler, false),
            Environment: env.GetValueOrDefault);

        env["GITHUB_RUN_ATTEMPT"] = "2";
        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseCli.Run(
            ["release", "check-cloudsmith-apt-identity"], output, overrides));
        Assert.IsEmpty(handler.Requests);
        env["GITHUB_RUN_ATTEMPT"] = "1";
        env["GITHUB_WORKFLOW_REF"] =
            WorkflowRef.Replace("/main", "/topic", StringComparison.Ordinal);
        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseCli.Run(
            ["release", "check-cloudsmith-apt-identity"], output, overrides));
        Assert.IsEmpty(handler.Requests);
        env["GITHUB_WORKFLOW_REF"] = WorkflowRef;
        int? exit = ReleaseCli.Run(["release", "check-cloudsmith-apt-identity"], output, overrides);

        Assert.AreEqual(0, exit);
        CollectionAssert.AreEqual(IdentityRequests,
            handler.Requests.Select(request => request.Uri.AbsolutePath).ToArray());
        Assert.Contains("audience=cloudsmith", handler.Requests[0].Uri.Query);
        Assert.AreEqual("fixture-request-token",
            handler.Requests[0].Headers.Authorization?.Parameter);
        Assert.AreEqual("application/json", handler.Requests[1].ContentType);
        using JsonDocument exchange = JsonDocument.Parse(handler.Requests[1].Body);
        Assert.AreEqual(ServiceSlug, exchange.RootElement.GetProperty("service_slug").GetString());
        Assert.AreEqual("fixture-github-jwt",
            exchange.RootElement.GetProperty("oidc_token").GetString());
        Assert.AreEqual("Bearer fixture-cloudsmith-jwt",
            Assert.ContainsSingle(handler.Requests[2].Headers.GetValues("X-Api-Key")));
        Assert.DoesNotContain("fixture-", output.ToString());
    }

    [TestMethod]
    public async Task IdentityCheckRejectsAnAuthenticatedDifferentAccount()
    {
        using var handler = new ScriptedHttpHandler((_, step) => Reply(HttpStatusCode.OK,
            step switch
            {
                0 => """{"value":"fixture-github-jwt"}""",
                1 => """{"token":"fixture-cloudsmith-jwt"}""",
                _ => """{"authenticated":true,"slug":"other-service"}""",
            }));
        using var client = new HttpClient(handler);
        var publisher = new CloudsmithAptPublication(client,
            EnvironmentVariables().GetValueOrDefault);
        await Assert.ThrowsExactlyAsync<InvalidDataException>(
            () => publisher.CheckIdentityAsync(context.CancellationToken));
        Assert.HasCount(3, handler.Requests);
    }

    [TestMethod]
    public async Task IdentityCheckStopsBeforeExchangeOnOversizedProviderMetadata()
    {
        using var handler = new ScriptedHttpHandler((_, _) => new(HttpStatusCode.OK)
        {
            Content = new ByteArrayContent(new byte[70 * 1024]),
        });
        using var client = new HttpClient(handler);
        var publisher = new CloudsmithAptPublication(client,
            EnvironmentVariables().GetValueOrDefault);
        await Assert.ThrowsExactlyAsync<IOException>(
            () => publisher.CheckIdentityAsync(context.CancellationToken));
        Assert.HasCount(1, handler.Requests);
    }

    [TestMethod]
    [DataRow(201, true, false)]
    [DataRow(409, false, false)]
    [DataRow(503, false, true)]
    public async Task CreationUsesOriginalBytesAndProjectsActualHttpOutcome(int status,
        bool acknowledged, bool ambiguous)
    {
        using var handler = new ScriptedHttpHandler((_, step) => step switch
        {
            0 => Reply(HttpStatusCode.OK, """{"value":"fixture-github-jwt"}"""),
            1 => Reply(HttpStatusCode.OK, """{"token":"fixture-cloudsmith-jwt"}"""),
            2 => Reply(HttpStatusCode.Created, """
                {"identifier":"reserved","upload_url":"https://fixture.s3.amazonaws.com/",
                 "upload_fields":{"key":"fixture-upload"}}
                """),
            3 => Reply(HttpStatusCode.NoContent, ""),
            _ => Reply((HttpStatusCode)status, ""),
        }, captureBody: true);
        using var client = new HttpClient(handler);
        var publisher = new CloudsmithAptPublication(client,
            EnvironmentVariables().GetValueOrDefault);
        DirectoryInfo scratch = Directory.CreateTempSubdirectory("cloudsmith-apt-test-");
        try
        {
            Directory.CreateDirectory(Path.Combine(scratch.FullName, "packages"));
            File.WriteAllBytes(Path.Combine(scratch.FullName, Debian.Path), Original);
            ReleaseWriteStep result = await publisher.PublishAsync(Debian, scratch.FullName,
                context.CancellationToken);
            OperationAttempt attempt = PublicationBinding.Project(result);
            Assert.AreEqual(acknowledged, attempt.Acknowledged);
            Assert.AreEqual(ambiguous, attempt.Ambiguous);
            Assert.AreEqual(new OperationId("cloudsmith-apt", "debian-trixie"), attempt.Operation);
            Assert.HasCount(5, handler.Requests);
            Assert.AreEqual("/v1/files/hcoona/one/", handler.Requests[2].Uri.AbsolutePath);
            Assert.AreEqual("application/json", handler.Requests[2].ContentType);
            using JsonDocument reservation = JsonDocument.Parse(handler.Requests[2].Body);
            Assert.AreEqual(Debian.Name,
                reservation.RootElement.GetProperty("filename").GetString());
            Assert.AreEqual("5289df737df57326fcdd22597afb1fac",
                reservation.RootElement.GetProperty("md5_checksum").GetString());
            Assert.AreEqual("post", reservation.RootElement.GetProperty("method").GetString());
            Assert.AreEqual("multipart/form-data", handler.Requests[3].ContentType);
            Assert.Contains(Debian.Name, handler.Requests[3].Body);
            Assert.IsFalse(handler.Requests[3].Headers.Contains("X-Api-Key"));
            Assert.AreEqual("/v1/packages/hcoona/one/upload/deb/",
                handler.Requests[4].Uri.AbsolutePath);
            Assert.AreEqual("application/json", handler.Requests[4].ContentType);
            using JsonDocument payload = JsonDocument.Parse(handler.Requests[4].Body);
            Assert.AreEqual("reserved",
                payload.RootElement.GetProperty("package_file").GetString());
            Assert.AreEqual("debian/trixie",
                payload.RootElement.GetProperty("distribution").GetString());
            Assert.AreEqual("main", payload.RootElement.GetProperty("component").GetString());
            Assert.IsFalse(payload.RootElement.GetProperty("republish").GetBoolean());
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    private static HttpResponseMessage Reply(HttpStatusCode code, string text) =>
        new(code) { Content = new StringContent(text) };

    private static Dictionary<string, string> EnvironmentVariables() => new(StringComparer.Ordinal)
    {
        ["GITHUB_REPOSITORY"] = "hcoona/three",
        ["GITHUB_REF"] = "refs/heads/main",
        ["GITHUB_WORKFLOW_REF"] = WorkflowRef,
        ["GITHUB_EVENT_NAME"] = "workflow_dispatch",
        ["GITHUB_RUN_ATTEMPT"] = "1",
        ["CLOUDSMITH_SERVICE_SLUG"] = ServiceSlug,
        ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"] = "fixture-request-token",
        ["ACTIONS_ID_TOKEN_REQUEST_URL"] =
            "https://runner.actions.githubusercontent.com/id?api-version=2.0",
    };
}
