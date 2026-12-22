using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Hcoona.CfDdnsUpdater.Tests;

[Collection(TestCollectionDefinition.Name)]
public sealed class CycleTests
{
    private const string Address = "8.8.8.8";
    private static readonly Uri Endpoint = new("https://api.invalid/");

    // The owner-local TLC test checks the complete table against the model.
    public static TheoryData<string, string, string, string, int> Cycles()
    {
        var rows = new TheoryData<string, string, string, string, int>();
        using JsonDocument document = JsonDocument.Parse(
            File.ReadAllBytes(Path.Join(AppContext.BaseDirectory, "cycles.json")));
        foreach (JsonElement row in document.RootElement.EnumerateArray())
        {
            rows.Add(
                row[0].GetString()!,
                row[1].GetString()!,
                row[2].GetString()!,
                row[3].GetString()!,
                row[4].GetInt32());
        }

        return rows;
    }

    [Theory]
    [MemberData(nameof(Cycles))]
    public async Task ReconcileBothOwners(
        string left, string right, string leftResult, string rightResult, int exit)
    {
        var first = new Target("one", left);
        var second = new Target("two", right);
        var configuration = new CloudflareConfiguration(
            "synthetic", [first.Name, second.Name], DisableIpv6: true);
        using var trace = new RecordingHttpMessageHandler([
            _ => new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("ip=" + Address),
            },
        ]);
        using var traceClient = new HttpClient(trace);
        using var api = new RecordingHttpMessageHandler(
            Enumerable.Repeat<Func<HttpRequestMessage, HttpResponseMessage>>(
                request => first.Reply(request) ?? second.Reply(request)
                    ?? new HttpResponseMessage(HttpStatusCode.BadRequest),
                8));
        using var client = new HttpClient(api) { BaseAddress = Endpoint };
        var cloudflare = new CloudflareApiClient(client, configuration);
        var logger = new RecordingLogger<ReconciliationApp>();
        var app = new ReconciliationApp(
            logger,
            configuration,
            new TraceIpDiscoveryService(traceClient, NullLogger<TraceIpDiscoveryService>.Instance),
            new CloudflareZoneResolver(cloudflare, NullLogger<CloudflareZoneResolver>.Instance),
            new CloudflareDnsRecordClient(cloudflare));

        using var recorder = ActivityRecorder.Start(CloudflareTelemetry.ActivitySourceName);
        int actual = await app.RunAsync(TestContext.Current.CancellationToken);

        // Check outside the handler: the app catches target-scoped exceptions.
        // Require order within an owner but allow either owner to go first.
        Assert.Equal(new Uri("https://1.1.1.1/cdn-cgi/trace"), Assert.Single(trace.Requests).RequestUri);
        var remaining = new List<CapturedHttpRequest>(api.Requests);
        first.Check(remaining, leftResult, recorder);
        second.Check(remaining, rightResult, recorder);
        Assert.Empty(remaining);
        Assert.Equal(exit, actual);
        string[] results = [leftResult, rightResult];
        Assert.EndsWith(
            $"finished: {results.Count(r => r == "created")} created, "
            + $"{results.Count(r => r == "updated")} updated, "
            + $"{results.Count(r => r == "unchanged")} no-op, "
            + $"{results.Count(r => r is "blocked" or "denied")} failed.",
            logger.Messages[^1],
            StringComparison.Ordinal);
    }

    private sealed record Target(string Id, string Profile)
    {
        internal string Name => Id + ".example.org";
        private Uri Zone => new(Endpoint, $"zones?name={Name}&page=1&per_page=100");
        private Uri Records => new(Endpoint, $"zones/{Id}/dns_records");
        private Uri Record => new(Endpoint, $"zones/{Id}/dns_records/{Id}-1");

        private Uri Page(int number) => new(Records, $"?name={Name}&page={number}&per_page=100");

        internal HttpResponseMessage? Reply(HttpRequestMessage request)
        {
            Uri? uri = request.RequestUri;
            if (uri == Zone)
            {
                return Profile == "zoneError" ? Denied() :
                    Json(new { success = true, result = new[] { new { id = Id, name = Name } } });
            }

            if (uri == Page(1) || uri == Page(2))
            {
                int page = uri == Page(1) ? 1 : 2;
                if (page == 2 && Profile == "pageError")
                {
                    return Denied();
                }

                string type = (page, Profile) switch
                {
                    (1, "current" or "stale" or "duplicate" or "proxy" or "pageError") => "A",
                    (2, "duplicate") => "A",
                    (2, "alias") => "CNAME",
                    _ => "TXT",
                };
                string content = type switch
                {
                    "TXT" => "unchanged",
                    "CNAME" => "alias.example.org",
                    _ => Profile is "current" or "proxy" || page == 2 ? Address : "8.8.4.4",
                };
                var row = new
                {
                    id = $"{Id}-{page}",
                    name = Name,
                    type,
                    content,
                    ttl = 300,
                    proxied = Profile == "proxy" && page == 1,
                    comment = Id,
                    tags = new[] { "host:" + Id },
                    settings = new { ipv4_only = true },
                };
                return Json(new
                {
                    success = true,
                    result = new[] { row },
                    result_info = new { page, per_page = 1, count = 1, total_count = 2, total_pages = 2 },
                });
            }

            if (uri != Records && uri != Record)
            {
                return null;
            }

            return Profile == "writeError" ? Denied() : Json(new
            {
                success = true,
                result = new { id = Id + "-1", name = Name, type = "A", content = Address },
            });
        }

        internal void Check(List<CapturedHttpRequest> remaining, string result, ActivityRecorder recorder)
        {
            Uri[] paths = [Zone, Page(1), Page(2), Records, Record];
            bool Owns(CapturedHttpRequest r) => r.RequestUri is { } uri && paths.Contains(uri);
            CapturedHttpRequest[] sent = [.. remaining.Where(Owns)];
            remaining.RemoveAll(Owns);
            var expected = new List<(HttpMethod, Uri?)> { (HttpMethod.Get, Zone) };
            if (Profile != "zoneError")
            {
                expected.Add((HttpMethod.Get, Page(1)));
                expected.Add((HttpMethod.Get, Page(2)));
            }

            object? body = null;
            if (result is "created" or "denied")
            {
                expected.Add((HttpMethod.Post, Records));
                body = new { name = Name, type = "A", content = Address, ttl = 1, proxied = false };
            }
            else if (result == "updated")
            {
                expected.Add((HttpMethod.Put, Record));
                body = new
                {
                    name = Name,
                    type = "A",
                    content = Address,
                    ttl = 300,
                    proxied = false,
                    comment = Id,
                    tags = new[] { "host:" + Id },
                    settings = new { ipv4_only = true },
                };
            }

            Assert.Equal(expected, sent.Select(r => (r.Method, r.RequestUri)));
            string operation = Profile == "zoneError"
                ? CloudflareTelemetry.ZoneResolutionActivityName
                : CloudflareTelemetry.ReconciliationTargetActivityName;
            var span = Assert.Single(
                recorder.StoppedActivities,
                activity => activity.OperationName == operation
                    && Equals(activity.GetTagItem(CloudflareTelemetry.DomainTagName), Name));
            string outcome = result switch
            {
                "unchanged" => "no-op",
                "blocked" or "denied" => "failure",
                _ => result,
            };
            Assert.Equal(outcome, span.GetTagItem(CloudflareTelemetry.OutcomeTagName));
            if (body is not null)
            {
                Assert.True(JsonNode.DeepEquals(
                    JsonSerializer.SerializeToNode(body), JsonNode.Parse(sent[^1].Body)));
            }
        }

        private static HttpResponseMessage Denied() =>
            Json(new { success = false, errors = new[] { new { message = "Denied" } } });

        private static HttpResponseMessage Json(object value) => new(HttpStatusCode.OK)
        {
            Content = JsonContent.Create(value),
        };
    }
}
