using System.Net;
using System.Text.Json.Nodes;
using System.Text.Json;
using Microsoft.Extensions.Time.Testing;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class NuGetReleaseTests(TestContext context)
{
    [TestMethod]
    [TestCategory("DeliveryTlcConformance")]
    public void OfficialNuGetAnchorGateAgreesWithIndependentAvailabilityModel()
    {
        using var fixture = new NuGetReleaseTestFixture(official: true);
        ReleaseSubject subject = fixture.Prepared.Subject;
        ReleaseObservationResult available = fixture.Observe(ReleaseFileState.Available);
        ReleaseObservationResult absent = fixture.Observe(ReleaseFileState.Absent);
        string output = Assert.ContainsSingle(fixture.Prepared.Files).Output;
        foreach (string[] row in DeliveryModelOracle.Rows("AnchorAvailabilityOracle"))
        {
            if (row is not [var name, var primaryCase, var readCase, var gate])
                throw new AssertFailedException("Incomplete anchor availability observation.");
            ReleaseObservationResult initial = primaryCase == "preexisting" ? available : absent;
            ReleasePublicationResult? receipt = primaryCase switch
            {
                "preexisting" or "lost" => null,
                "refreshed" => new(subject, available, [], available, []),
                "acknowledged" => new(subject, absent,
                    [ReleaseWriteStep.FromPush(output, new(true, false, null, 1))], available, []),
                "failed" => new(subject, absent,
                    [ReleaseWriteStep.FromPush(output, new(false, false, "Controlled failure", 1))],
                    available, []),
                _ => throw new AssertFailedException(name),
            };
            ReleaseObservationResult? proof = readCase switch
            {
                "available" => available,
                "not-indexed" => absent,
                "unknown" => fixture.Observe(ReleaseFileState.Unknown),
                "no-read" => null,
                "other-request" => available with
                {
                    Observation = available.Observation with
                    {
                        Subject = subject with { Revision = new string('b', 40) },
                    },
                },
                "other-version" => available with
                {
                    Observation = available.Observation with
                    {
                        Files = [Assert.ContainsSingle(available.Observation.Files) with
                            { Version = "2.0.0" }],
                    },
                },
                "bytes-only" => fixture.Observe(ReleaseFileState.Exact),
                _ => throw new AssertFailedException(name),
            };
            bool allowed;
            try
            {
                allowed = ReleaseEngine.AnchorAllowed(ReleaseAdapters.NuGet, fixture.Preparation,
                    initial, receipt, proof);
            }
            catch (InvalidDataException) when (readCase is
                "other-request" or "other-version" or "bytes-only")
            {
                allowed = false;
            }
            Assert.AreEqual(gate == "allow", allowed, name);
        }
    }

    [TestMethod]
    public async Task PublishAsyncTransfersTheLibraryOutcomeWithoutInventingAnUploadCommand()
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleaseObservationResult initial = fixture.Observe(ReleaseFileState.Absent);
        ReleaseObservationResult exact = fixture.Observe(ReleaseFileState.Exact);
        using var transport = new NuGetReleaseTestFixture.UploadTransport(HttpStatusCode.Created);
        int reads = 0;

        ReleasePublicationResult publication = await ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, initial, fixture.Root, "controlled-read", "controlled-capability",
            (_, credential, _) =>
            {
                Assert.AreEqual("controlled-read", credential);
                return Task.FromResult(reads++ == 0 ? initial : exact);
            },
            (prepared, originals, endpoint, credential, token) =>
            {
                Assert.AreEqual("controlled-capability", credential);
                return NuGetPublisher.PushAsync(DestinationBindings.NuGet(prepared), originals,
                    endpoint, credential, token, transport);
            },
            context.CancellationToken);
        ReleaseCompletionResult result = ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            fixture.Preparation, initial,
            exact, publication);

        Assert.AreEqual(ReleaseBusinessState.Satisfied, result.Outcome.State);
        Assert.AreEqual(true, result.MutationAttempted);
        Assert.AreEqual(2, reads);
        Assert.AreEqual(1, transport.Sends);
        Assert.IsEmpty(result.Outcome.Uploads);
        Assert.AreEqual(publication.Invocation, result.Invocation);
        Assert.IsTrue(result.Invocation!.ReturnedSuccessfully);
    }

    [TestMethod]
    public async Task PublishAsyncFreshExactAvoidsMutation()
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleaseObservationResult initial = fixture.Observe(ReleaseFileState.Absent);
        ReleaseObservationResult fresh = fixture.Observe(ReleaseFileState.Exact);
        int pushes = 0;

        ReleasePublicationResult publication = await ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, initial, fixture.Root, "controlled-read", "controlled-capability",
            (_, _, _) => Task.FromResult(fresh), (_, _, _, _, _) =>
            { pushes++; throw new AssertFailedException("Exact state must not invoke upload."); },
            context.CancellationToken);
        ReleaseCompletionResult result = ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            fixture.Preparation, initial,
            fresh, publication);

        Assert.AreEqual(0, pushes);
        Assert.IsNull(publication.Invocation);
        Assert.AreSame(fresh, publication.Before);
        Assert.AreSame(fresh, publication.After);
        Assert.AreEqual(false, result.MutationAttempted);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, result.Outcome.State);
    }

    [TestMethod]
    [DataRow(false, "Exact", "Satisfied")]
    [DataRow(true, "Available", "Satisfied")]
    [DataRow(true, "Unknown", "Unknown")]
    [DataRow(false, "Absent", "Unsatisfied")]
    public async Task UnreadablePublisherRefreshStopsPushWithoutPrejudgingVerifier(bool official,
        string finalState, string expectedState)
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleasePreparationResult preparation = official
            ? WriteOfficialOriginal(fixture, Official()) : fixture.Preparation;
        ReleaseObservationResult Observe(ReleaseFileState state) => official
            ? OfficialObservation(preparation.Prepared, state) : fixture.Observe(state);
        using var client = new HttpClient(new ScriptedHttpHandler((_, _) =>
            new HttpResponseMessage(HttpStatusCode.ServiceUnavailable)));
        Task<ReleaseObservationResult> Read(PreparedRelease prepared, string credential,
            CancellationToken token)
        {
            var destination = DestinationBindings.NuGet(prepared);
            return official ? new NuGetOrgObservation(client).ObserveAsync(destination, "", token) :
                new GithubNuGetObservation(client).ObserveAsync(destination, credential, token);
        }
        var initial = Observe(ReleaseFileState.Absent);
        var publication = await ReleaseAdapters.NuGet.PublishAsync(
            preparation, initial, fixture.Root,
            "controlled-read", "controlled-capability", Read,
            (_, _, _, _, _) =>
                throw new AssertFailedException("Unknown refresh cannot issue a push."),
            context.CancellationToken);

        ReleaseFileState state = Enum.Parse<ReleaseFileState>(finalState);
        var final = state == ReleaseFileState.Unknown
            ? await Read(preparation.Prepared, "controlled-read", context.CancellationToken)
            : Observe(state);
        ReleaseObservationResult? anchor = official
            ? NuGetReleaseTestFixture.ExactAnchor(preparation.Prepared) : null;
        var completion = ReleaseEngine.Complete(
            ReleaseAdapters.NuGet, preparation, initial, final, publication, anchor, anchor);

        Assert.IsEmpty(publication.Steps);
        Assert.IsFalse(completion.MutationAttempted);
        Assert.IsNotEmpty(publication.Errors);
        CollectionAssert.AreEqual(publication.Errors, completion.Publication!.Errors);
        Assert.Contains(503, completion.Publication.Before.Reads.Select(read => read.Status));
        Assert.IsFalse(
            ReleaseEngine.AnchorAllowed(ReleaseAdapters.NuGet, preparation, initial, publication));
        Assert.AreEqual(Enum.Parse<ReleaseBusinessState>(expectedState), completion.Outcome.State);
    }

    [TestMethod]
    [DataRow("Conflict", "Passed")]
    [DataRow("Absent", "Missing")]
    public async Task PublishAsyncUnknownOrConflictBlocksMutation(string stateName,
        string qualificationName)
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleaseObservationResult blocked = fixture.Observe(
            Enum.Parse<ReleaseFileState>(stateName),
            Enum.Parse<ReleaseCheckStatus>(qualificationName));
        int pushes = 0;

        ReleasePublicationResult result = await ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, fixture.Observe(ReleaseFileState.Absent),
            fixture.Root, "controlled-read", "controlled-capability",
            (_, _, _) => Task.FromResult(blocked), (_, _, _, _, _) =>
            { pushes++; throw new AssertFailedException("Blocked state must not invoke upload."); },
            context.CancellationToken);

        Assert.AreEqual(0, pushes);
        Assert.IsNull(result.Invocation);
        Assert.IsNotEmpty(result.Errors);
        Assert.AreSame(blocked, result.After);
    }

    [TestMethod]
    // A package GitHub does not have yet is absent; the first upload creates it.
    public async Task PublishAsyncAbsentGithubPackagePermitsCreatingUpload()
    {
        using var fixture = new NuGetReleaseTestFixture();
        using var registry = new MissingPackageRegistry();
        using var client = new HttpClient(registry);
        int pushes = 0;

        ReleasePublicationResult result = await ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, fixture.Observe(ReleaseFileState.Absent),
            fixture.Root, "controlled-read", "controlled-capability",
            (prepared, credential, token) => new GithubNuGetObservation(client).ObserveAsync(
                DestinationBindings.NuGet(prepared), credential, token), (_, _, _, _, _) =>
            { pushes++; return Task.FromResult(new NativeLibraryResult(true, false, null, 1)); },
            context.CancellationToken);

        Assert.AreEqual(1, pushes);
        Assert.IsNotNull(result.Invocation);
        Assert.IsEmpty(result.Errors);
        Assert.AreEqual(ReleaseFileState.Absent, result.Before.Observation.Files[0].State);
        Assert.AreEqual(ReleaseCheckStatus.Passed, result.Before.Observation.Checks.Single(
            check => check.Id == "native-package-control").Status);
    }

    private sealed class MissingPackageRegistry : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,
            CancellationToken cancellation) => Task.FromResult(
            request.RequestUri!.AbsoluteUri == GithubNuGetObservation.ServiceIndex
                ? new HttpResponseMessage(HttpStatusCode.OK)
                {
                    Content = new StringContent(
                    "{\"version\":\"3.0.0\",\"resources\":["
                    + "{\"@type\":\"PackageBaseAddress/3.0.0\","
                    + "\"@id\":\"https://nuget.pkg.github.com/hcoona/download/\"},"
                    + "{\"@type\":\"PackagePublish/2.0.0\","
                    + "\"@id\":\"https://nuget.pkg.github.com/hcoona\"}]}")
                }
                : new HttpResponseMessage(HttpStatusCode.NotFound)
                { Content = new ByteArrayContent([]) });
    }

    [TestMethod]
    [DataRow("Exact", "Satisfied")]
    [DataRow("Absent", "Unknown")]
    public async Task PublishAsyncOfficialUploadAbnormalityReadsBackWithoutResend(
        string finalStateName, string outcomeName)
    {
        using var fixture = new NuGetReleaseTestFixture();
        using var transport = new NuGetReleaseTestFixture.UploadTransport(HttpStatusCode.Conflict);
        ReleaseObservationResult absent = fixture.Observe(ReleaseFileState.Absent);
        ReleaseObservationResult final = fixture.Observe(
            Enum.Parse<ReleaseFileState>(finalStateName));
        NativeLibraryResult? captured = null;
        int reads = 0;
        int invocations = 0;

        ReleasePublicationResult publication = await ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, absent, fixture.Root, "controlled-read", "controlled-capability",
            (_, _, _) => Task.FromResult(reads++ == 0 ? absent : final),
            async (prepared, originals, endpoint, credential, token) =>
            {
                invocations++;
                captured = await NuGetPublisher.PushAsync(DestinationBindings.NuGet(prepared),
                    originals, endpoint, credential, token, transport);
                return captured;
            }, context.CancellationToken);
        ReleaseCompletionResult result = ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            fixture.Preparation, absent,
            final, publication);

        Assert.AreEqual(1, invocations);
        Assert.AreEqual(1, transport.Sends);
        Assert.AreEqual(2, reads);
        Assert.IsNotNull(captured);
        Assert.IsFalse(captured.ReturnedSuccessfully);
        Assert.IsNotNull(captured.FailureType);
        Assert.AreEqual(captured, publication.Invocation);
        Assert.AreEqual(captured, result.Invocation);
        Assert.IsEmpty(publication.Errors);
        Assert.AreEqual(Enum.Parse<ReleaseBusinessState>(outcomeName), result.Outcome.State);
        Assert.AreEqual(true, result.MutationAttempted);
        // Official library evidence is never represented as an invented subprocess upload.
        Assert.IsEmpty(result.Outcome.Uploads);
    }

    [TestMethod]
    public void CompleteRequiresNativeMetadataVisibilityEvenWithExactArchive()
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleaseObservationResult exact = fixture.Observe(ReleaseFileState.Exact);
        ReleaseObservationResult final = exact with
        {
            Observation = exact.Observation with
            {
                Checks = [exact.Observation.Checks[0], new("native-metadata-visibility",
                    ReleaseCheckStatus.Missing)],
            },
        };
        ReleaseCompletionResult result = ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            fixture.Preparation, exact,
            final, null);

        Assert.AreEqual(ReleaseBusinessState.Unsatisfied, result.Outcome.State);
        Assert.Contains("native-metadata-visibility", string.Join(";", result.Outcome.Reasons));
        Assert.AreEqual(false, result.MutationAttempted);
    }

    // WD-REL-009: nuget.org completes on the exact version reported available, without
    // byte proof; a version already available is satisfied without claiming creation.
    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public void CompleteNuGetOrgAvailableVersionIsSatisfiedWithoutByteProof(bool preExisting)
    {
        PreparedRelease prepared = Official();
        ReleaseObservationResult available = OfficialObservation(prepared,
            ReleaseFileState.Available);
        ReleaseObservationResult initial = preExisting ? available
            : OfficialObservation(prepared, ReleaseFileState.Absent);
        var invocation = new NativeLibraryResult(true, false, null, 1);
        ReleasePublicationResult? published = preExisting ? null
            : new(prepared.Subject, initial, [ReleaseWriteStep.FromPush(
                prepared.Files[0].Output, invocation)], available, []);

        using var fixture = new NuGetReleaseTestFixture();
        ReleaseCompletionResult result = CompleteOfficial(fixture, prepared, initial, available,
            published, expectedExit: 0);

        Assert.AreEqual(ReleaseBusinessState.Satisfied, result.Outcome.State);
        Assert.AreEqual((bool?)!preExisting, result.MutationAttempted);
        Assert.AreEqual(preExisting ? null : invocation, result.Invocation);
    }

    [TestMethod]
    [DataRow("Absent", "Absent", "Available", 3, 0)]
    [DataRow("Unknown", "Available", "Available", 1, 1)]
    [DataRow("Conflict", "Available", "Available", 1, 1)]
    public void ObserveOfficialSettlesOnlyAbsentAfterSuccessfulUpload(string first, string second,
        string third, int expectedReads, int expectedExit)
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleasePreparationResult preparation = WriteOfficialOriginal(fixture, Official());
        PreparedRelease prepared = preparation.Prepared;
        ReleaseObservationResult absent = OfficialObservation(prepared, ReleaseFileState.Absent);
        string original = fixture.Write("official.json", preparation,
            TransferJson.Default.ReleasePreparationResult);
        string publisher = fixture.Write("publication.json",
            new ReleasePublicationResult(prepared.Subject, absent, [ReleaseWriteStep.FromPush(
                prepared.Files[0].Output, new(true, false, null, 1))], absent, []),
            TransferJson.Default.ReleasePublicationResult);
        string[] states = [first, second, third];
        using var output = new StringWriter();
        int reads = 0;

        int? exit = ReleaseCli.Run(["release", "observe-nuget", original, fixture.Root,
            publisher], output, new(ObserveNuGet: (subject, credential, _) =>
            {
                Assert.AreEqual(prepared.Subject, subject.Subject);
                Assert.IsEmpty(credential);
                if (reads == expectedReads)
                    throw new AssertFailedException("Unexpected additional settling read.");
                return Task.FromResult(OfficialObservation(subject,
                    Enum.Parse<ReleaseFileState>(states[reads++])));
            }, SettleInterval: TimeSpan.Zero));

        Assert.AreEqual(expectedExit, exit);
        Assert.AreEqual(expectedReads, reads);
        ReleaseObservationResult evidence = JsonSerializer.Deserialize(output.ToString(),
            TransferJson.Default.ReleaseObservationResult)!;
        Assert.AreEqual(Enum.Parse<ReleaseFileState>(states[expectedReads - 1]),
            Assert.ContainsSingle(evidence.Observation.Files).State);
    }

    [TestMethod]
    [DoNotParallelize]
    public void PublishRejectsSubstitutedOfficialOriginal()
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleasePreparationResult preparation = WriteOfficialOriginal(fixture, Official());
        string transfer = fixture.Write("official.json", preparation,
            TransferJson.Default.ReleasePreparationResult);
        string initial = fixture.Write("initial.json",
            OfficialObservation(preparation.Prepared, ReleaseFileState.Absent),
            TransferJson.Default.ReleaseObservationResult);
        File.AppendAllText(Path.Combine(fixture.Root, preparation.Prepared.Files[0].Path),
            "substituted bytes");
        using var output = new StringWriter();
        using var error = new StringWriter();
        string? previous = Environment.GetEnvironmentVariable("NUGET_API_KEY");
        try
        {
            Environment.SetEnvironmentVariable("NUGET_API_KEY", "controlled-key");
            Assert.AreEqual(
                2, Program.Run(["release", "publish-nuget", transfer, fixture.Root, initial],
                output, error));
        }
        finally
        {
            Environment.SetEnvironmentVariable("NUGET_API_KEY", previous);
        }
        Assert.IsEmpty(output.ToString());
        Assert.Contains("original native package bytes", error.ToString());
    }

    [TestMethod]
    [DataRow(true, false)]
    [DataRow(true, true)]
    [DataRow(false, false)]
    [DataRow(false, true)]
    public async Task FirstSettleReadDeadlineProducesValidUnknownNuGetCompletion(
        bool official, bool swallowCancellation)
    {
        using var fixture = new NuGetReleaseTestFixture();
        ReleasePreparationResult preparation = official
            ? WriteOfficialOriginal(fixture, Official()) : fixture.Preparation;
        ReleaseObservationResult initial = official
            ? OfficialObservation(preparation.Prepared, ReleaseFileState.Absent)
            : fixture.Observe(ReleaseFileState.Absent);
        var clock = new FakeTimeProvider();
        TimeSpan deadline = TimeSpan.FromMinutes(15);

        ReleaseObservationResult final = await ReleaseEngine.SettleAsync(preparation.Prepared,
            (_, token) =>
            {
                clock.Advance(deadline);
                if (swallowCancellation)
                    return Task.FromResult(official
                        ? OfficialObservation(preparation.Prepared, ReleaseFileState.Unknown)
                        : fixture.Observe(ReleaseFileState.Unknown));
                token.ThrowIfCancellationRequested();
                throw new AssertFailedException("Observation escaped the settle deadline.");
            }, initial, deadline, TimeSpan.Zero, context.CancellationToken, clock);

        ReleaseAdapters.NuGet.ValidateObservation(preparation, final);
        Assert.AreEqual(ReleaseFileState.Unknown,
            Assert.ContainsSingle(final.Observation.Files).State);
        Assert.IsTrue(final.Observation.Checks.All(check =>
            check.Status == ReleaseCheckStatus.TimedOut));
        string output = Assert.ContainsSingle(preparation.Prepared.Files).Output;
        var publication = new ReleasePublicationResult(preparation.Prepared.Subject, initial,
            [ReleaseWriteStep.FromPush(output, new(true, false, null, 1))], initial, []);
        ReleaseObservationResult? anchor = official
            ? NuGetReleaseTestFixture.ExactAnchor(preparation.Prepared) : null;
        ReleaseCompletionResult completion = ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            preparation, initial, final, publication, anchor, anchor);
        Assert.AreEqual(ReleaseBusinessState.Unknown, completion.Outcome.State);
        Assert.AreEqual(true, completion.MutationAttempted);
    }

    // An accepted nuget.org upload not listed within about 15 minutes is uncertain and
    // returns to the owner; re-dispatching the same revision observes it without an upload.
    // The deadline cuts an in-flight read or a delay.
    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public async Task NuGetOrgUnlistedAfterBoundIsUnknownAndRedispatchIsSatisfied(
        bool hangingRead)
    {
        using var fixture = new NuGetReleaseTestFixture();
        PreparedRelease prepared = Official();
        ReleasePreparationResult preparation = WriteOfficialOriginal(fixture, prepared);
        ReleaseObservationResult absent = OfficialObservation(prepared, ReleaseFileState.Absent);
        var invocation = new NativeLibraryResult(true, false, null, 1);
        int reads = 0;
        ReleaseObservationResult final = await ReleaseEngine.SettleAsync(prepared,
            async (_, token) =>
            {
                if (reads++ == 0 || !hangingRead) return absent;
                await Assert.ThrowsAsync<OperationCanceledException>(() =>
                    Task.Delay(Timeout.Infinite, token));
                return OfficialObservation(prepared, ReleaseFileState.Unknown);
            }, absent, TimeSpan.FromMilliseconds(200),
            hangingRead ? TimeSpan.Zero : Timeout.InfiniteTimeSpan, context.CancellationToken);

        ReleaseObservationResult anchor = NuGetReleaseTestFixture.ExactAnchor(
            preparation.Prepared);
        ReleaseCompletionResult result = ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            preparation, absent, final, new(prepared.Subject, absent,
                [ReleaseWriteStep.FromPush(prepared.Files[0].Output, invocation)], absent, []),
            anchor, anchor);

        Assert.AreEqual(TimeSpan.FromMinutes(15), ReleaseEngine.DefaultSettleDeadline);
        Assert.AreEqual(hangingRead ? 2 : 1, reads);
        Assert.AreEqual(ReleaseFileState.Unknown, final.Observation.Files[0].State);
        Assert.AreEqual(ReleaseBusinessState.Unknown, result.Outcome.State);
        Assert.AreEqual(true, result.MutationAttempted);
        Assert.IsTrue(result.Outcome.Reasons.Any(reason => reason.Contains("re-dispatch",
            StringComparison.Ordinal)));

        ReleaseObservationResult available = OfficialObservation(prepared,
            ReleaseFileState.Available);
        ReleaseCompletionResult redispatch = ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            preparation, available, available, null, anchor, anchor);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, redispatch.Outcome.State);
        Assert.AreEqual(false, redispatch.MutationAttempted);
    }

    // GitHub Packages Buddy keeps exact byte readback; the core rejects a version-only state.
    [TestMethod]
    public async Task PublishAsyncBuddyRejectsVersionOnlyStateBeforeUpload()
    {
        using var fixture = new NuGetReleaseTestFixture();
        await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, fixture.Observe(ReleaseFileState.Absent),
                fixture.Root, "controlled-read", "controlled-capability",
            (_, _, _) => Task.FromResult(fixture.Observe(ReleaseFileState.Available)),
            (_, _, _, _, _) => throw new AssertFailedException("Available must not upload."),
            context.CancellationToken));
    }

    [TestMethod]
    public void CompleteBuddyRejectsVersionOnlyState()
    {
        using var fixture = new NuGetReleaseTestFixture();
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            fixture.Preparation, fixture.Observe(ReleaseFileState.Exact),
            fixture.Observe(ReleaseFileState.Available), null));
    }

    [TestMethod]
    public void CompleteNuGetOrgRejectsByteEvidenceOnVersionOnlyState()
    {
        using var fixture = new NuGetReleaseTestFixture();
        PreparedRelease prepared = Official();
        ReleasePreparationResult preparation = WriteOfficialOriginal(fixture, prepared);
        ReleaseObservationResult available = OfficialObservation(prepared,
            ReleaseFileState.Available);
        ReleaseObservationResult sized = available with
        {
            Observation = available.Observation with
            { Files = [available.Observation.Files[0] with { Size = 1 }] }
        };
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseEngine.Complete(ReleaseAdapters.NuGet,
            preparation, sized, sized, null));
    }

    [TestMethod]
    public void CompleteNuGetOrgRejectsMissingAnchorEvenWhenVersionIsAvailable()
    {
        using var fixture = new NuGetReleaseTestFixture(official: true);
        string preparation = fixture.Write("anchorless.json", fixture.Preparation with
        {
            Prepared = fixture.Prepared with { Anchor = null },
        }, TransferJson.Default.ReleasePreparationResult);
        string available = Observation(fixture, "available.json", ReleaseFileState.Available);
        using var output = new StringWriter();

        InvalidDataException error = Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseCli.Run(["release", "complete-nuget", preparation, available, available, "-"],
                output));
        Assert.Contains("requires a GitHub anchor", error.Message);
        Assert.AreEqual("", output.ToString());
    }

    private static PreparedRelease Official() => new(
        new(new string('a', 40), "refs/heads/main", "phi-failure-detector",
            "src/public/lib/PhiFailureDetector/workflow-delivery.release-unit.yml", "official",
            "nugetorg", false),
        [new("package", "original", "nuget-package", "PhiFailureDetector", "1.0.0",
            "PhiFailureDetector.1.0.0.nupkg", 1, new string('b', 64))],
        [.. NuGetPreparation.Required], NuGetPreparation.Required.Select(id =>
            new ReleaseCheck(id, ReleaseCheckStatus.Passed)).ToArray());

    private static ReleaseObservationResult OfficialObservation(PreparedRelease prepared,
        ReleaseFileState state)
    {
        ReleaseFile file = prepared.Files[0];
        return new(new(prepared.Subject,
            [new(file.Output, file.Name, file.Version, state, null, null)],
            NuGetOrgObservation.RequiredChecks,
            [new("native-metadata-visibility", ReleaseCheckStatus.Passed)]),
            []);
    }

    private static ReleaseCompletionResult CompleteOfficial(NuGetReleaseTestFixture fixture,
        PreparedRelease prepared, ReleaseObservationResult initial, ReleaseObservationResult final,
        ReleasePublicationResult? publication, int expectedExit)
    {
        ReleasePreparationResult preparation = WriteOfficialOriginal(fixture, prepared);
        string input = fixture.Write("official.json", preparation,
            TransferJson.Default.ReleasePreparationResult);
        string before = fixture.Write("initial.json", initial,
            TransferJson.Default.ReleaseObservationResult);
        string after = fixture.Write("final.json", final,
            TransferJson.Default.ReleaseObservationResult);
        string publisher = publication is null ? "-" : fixture.Write("publication.json",
            publication, TransferJson.Default.ReleasePublicationResult);
        using var output = new StringWriter();
        using var error = new StringWriter();

        string anchor = fixture.Write("anchor.json",
            NuGetReleaseTestFixture.ExactAnchor(preparation.Prepared),
            TransferJson.Default.ReleaseObservationResult);
        Assert.AreEqual(expectedExit, Program.Run(["release", "complete-nuget", input, before,
            after, publisher, anchor, anchor, "-"], output, error), error.ToString());
        Assert.IsEmpty(error.ToString());
        return JsonSerializer.Deserialize(output.ToString(),
            TransferJson.Default.ReleaseCompletionResult)!;
    }

    private static ReleasePreparationResult WriteOfficialOriginal(NuGetReleaseTestFixture fixture,
        PreparedRelease prepared)
    {
        ReleaseFile file = Assert.ContainsSingle(prepared.Files);
        string archive = Path.Combine(fixture.Root, file.Path);
        using (var zip = System.IO.Compression.ZipFile.Open(archive,
            System.IO.Compression.ZipArchiveMode.Create))
        using (var writer = new StreamWriter(zip.CreateEntry("package.nuspec").Open()))
            writer.Write("<package><metadata><id>PhiFailureDetector</id>"
                + "<version>1.0.0</version><authors>hcoona</authors>"
                + "<description>Controlled archive</description></metadata></package>");
        var native = new Dictionary<string, string>(fixture.Preparation.Native,
            StringComparer.Ordinal)
        {
            ["PackageId"] = file.Name,
            ["AssemblyName"] = file.Name,
            ["TargetFramework"] = "",
            ["DocumentationFile"] = "",
        };
        return fixture.Preparation with
        {
            Prepared = NuGetReleaseTestFixture.WithAnchor(prepared with
            {
                Files = [file with { Size = new FileInfo(archive).Length,
                    Sha256 = WorkflowDelivery.Ecosystems.DotNetPackageArchive.Digest(archive) }]
            }),
            Native = native,
        };
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task OriginalSubstitutedArchiveRejectsBeforeDependencyCalls(bool duringRead)
    {
        using var fixture = new NuGetReleaseTestFixture();
        if (!duringRead) File.AppendAllText(fixture.Archive, "substituted");
        int reads = 0;
        int pushes = 0;

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, fixture.Observe(ReleaseFileState.Absent), fixture.Root,
            "controlled-read", "controlled-capability", (_, _, _) =>
            {
                reads++;
                File.AppendAllText(fixture.Archive, "substituted");
                return Task.FromResult(fixture.Observe(ReleaseFileState.Absent));
            }, (_, _, _, _, _) =>
            { pushes++; throw new AssertFailedException("Substituted archive must not upload."); },
            context.CancellationToken));

        Assert.AreEqual(duringRead ? 1 : 0, reads);
        Assert.AreEqual(0, pushes);
    }

    [TestMethod]
    public async Task DryRunCannotReachThePublisher()
    {
        using var fixture = new NuGetReleaseTestFixture(dryRun: true);
        int calls = 0;
        await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            ReleaseAdapters.NuGet.PublishAsync(
            fixture.Preparation, fixture.Observe(ReleaseFileState.Absent), fixture.Root,
            "controlled-read", "controlled-capability", (_, _, _) =>
            { calls++; throw new AssertFailedException("Dry-run publication cannot observe."); },
            (_, _, _, _, _) =>
            { calls++; throw new AssertFailedException("Dry run cannot upload."); },
            context.CancellationToken));
        Assert.AreEqual(0, calls);
    }

    [TestMethod]
    public void PrepareControlledNativeResultTransfersQualifiedPreparation()
    {
        using var fixture = new NuGetReleaseTestFixture();
        var request = new ReleasePreparationRequest(fixture.Prepared.Subject, fixture.Root,
            Path.Combine(fixture.Root, "preparation-scratch"));
        string requestPath = fixture.Write("request.json", request,
            TransferJson.Default.ReleasePreparationRequest);
        using var output = new StringWriter();
        int prepares = 0;

        int? exit = ReleaseCli.Run(["release", "prepare-nuget", requestPath], output,
            new(Prepare: (captured, _) =>
            {
                prepares++;
                Assert.AreEqual(request, captured);
                return Task.FromResult(fixture.Preparation);
            }));

        Assert.AreEqual(0, exit);
        Assert.AreEqual(1, prepares);
        ReleasePreparationResult transfer = JsonSerializer.Deserialize(output.ToString(),
            TransferJson.Default.ReleasePreparationResult)!;
        Assert.AreEqual(fixture.Prepared.Subject, transfer.Prepared.Subject);
        Assert.AreEqual(fixture.Prepared.Files[0], Assert.ContainsSingle(transfer.Prepared.Files));
        Assert.AreEqual(fixture.Preparation.Native["AssemblyInformationalVersion"],
            transfer.Native["AssemblyInformationalVersion"]);
        Assert.IsEmpty(transfer.Errors);
        Assert.AreEqual(fixture.Archive, NuGetDestinationAdapter.Original(transfer,
            fixture.Root).Path);
    }

    [TestMethod]
    public async Task CompleteTransfersTheNativePushEvidence()
    {
        using var fixture = new NuGetReleaseTestFixture();
        string initial = Observation(fixture, "initial.json", ReleaseFileState.Absent);
        string final = Observation(fixture, "final.json", ReleaseFileState.Exact);
        using var transport = new NuGetReleaseTestFixture.UploadTransport(HttpStatusCode.Created);
        NativeLibraryResult invocation = await NuGetPublisher.PushAsync(
            DestinationBindings.NuGet(fixture.Prepared), fixture.Root,
            NuGetPublisher.GithubEndpoint, "controlled-capability", context.CancellationToken,
            transport);
        string publisher = fixture.Write("publisher.json", new ReleasePublicationResult(
            fixture.Prepared.Subject, fixture.Observe(ReleaseFileState.Absent),
            [ReleaseWriteStep.FromPush(fixture.Prepared.Files[0].Output, invocation)],
            fixture.Observe(ReleaseFileState.Exact), []),
            TransferJson.Default.ReleasePublicationResult);
        using var output = new StringWriter();

        int? exit = ReleaseCli.Run(["release", "complete-nuget", Preparation(fixture),
            initial, final, publisher], output);

        Assert.AreEqual(0, exit);
        ReleaseCompletionResult result = JsonSerializer.Deserialize(output.ToString(),
            TransferJson.Default.ReleaseCompletionResult)!;
        Assert.AreEqual(fixture.Prepared.Subject, result.Outcome.Subject);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, result.Outcome.State);
        Assert.AreEqual(true, result.MutationAttempted);
        Assert.AreEqual(invocation, result.Invocation);
        Assert.IsEmpty(result.Outcome.Uploads);
        Assert.IsEmpty(result.Outcome.Reasons);
    }

    [TestMethod]
    public void CompleteMissingPublisherRemainsUnknown()
    {
        using var fixture = new NuGetReleaseTestFixture();
        string initial = Observation(fixture, "initial.json", ReleaseFileState.Absent);
        string final = Observation(fixture, "final.json", ReleaseFileState.Exact);
        using var output = new StringWriter();

        int? exit = ReleaseCli.Run(["release", "complete-nuget", Preparation(fixture),
            initial, final, "-"], output);

        Assert.AreEqual(1, exit);
        ReleaseCompletionResult result = JsonSerializer.Deserialize(output.ToString(),
            TransferJson.Default.ReleaseCompletionResult)!;
        Assert.AreEqual(ReleaseBusinessState.Unknown, result.Outcome.State);
        Assert.IsNull(result.MutationAttempted);
        Assert.IsNull(result.Invocation);
        Assert.Contains("Required publication result is missing", string.Join(";",
            result.Outcome.Reasons));
    }

    [TestMethod]
    public void CompleteMissingFinalObservationFileCannotReportCompletion()
    {
        using var fixture = new NuGetReleaseTestFixture();
        string exact = Observation(fixture, "exact.json", ReleaseFileState.Exact);
        using var output = new StringWriter();

        Assert.ThrowsExactly<FileNotFoundException>(() => ReleaseCli.Run(
            ["release", "complete-nuget", Preparation(fixture), exact,
                Path.Combine(fixture.Root, "missing-final.json"), "-"], output));

        Assert.AreEqual("", output.ToString());
    }

    [TestMethod]
    public void CompleteRejectsNullPublicationInsteadOfTreatingItAsMissing()
    {
        using var fixture = new NuGetReleaseTestFixture();
        string preparation = Preparation(fixture);
        string exact = Observation(fixture, "exact.json", ReleaseFileState.Exact);
        string publisher = fixture.WriteText("publisher.json", "null");
        string initial = Observation(fixture, "initial.json", ReleaseFileState.Absent);
        using var output = new StringWriter();

        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseCli.Run(
            ["release", "complete-nuget", preparation, initial, exact, publisher], output));

        Assert.AreEqual("", output.ToString());
    }

    [TestMethod]
    public void DescribeRejectsNumericObservationState()
    {
        using var fixture = new NuGetReleaseTestFixture(dryRun: true);
        string preparation = Preparation(fixture);
        string observation = Observation(fixture, "observed.json", ReleaseFileState.Exact);
        JsonObject root = JsonNode.Parse(File.ReadAllText(observation))!.AsObject();
        root["observation"]!["files"]![0]!["state"] = 17;
        File.WriteAllText(observation, root.ToJsonString());
        using var output = new StringWriter();

        Assert.ThrowsExactly<JsonException>(() => ReleaseCli.Run(
            ["release", "describe-nuget", preparation, observation], output));

        Assert.AreEqual("", output.ToString());
    }

    [TestMethod]
    public void PublishRejectsDuplicatePreparationBeforeCredentialResolution()
    {
        using var fixture = new NuGetReleaseTestFixture();
        string preparation = Preparation(fixture);
        string text = File.ReadAllText(preparation);
        File.WriteAllText(preparation, "{\"prepared\":null," + text.TrimStart()[1..]);
        using var output = new StringWriter();
        using var error = new StringWriter();

        Assert.AreEqual(2, Program.Run(["release", "publish-nuget", preparation,
            fixture.Root, "unread-initial"], output, error));

        Assert.AreEqual("", output.ToString());
        Assert.Contains("Duplicate", error.ToString());
    }

    [TestMethod]
    public void ObserveSubstitutedOriginalRejectsBeforeObservation()
    {
        using var fixture = new NuGetReleaseTestFixture();
        string preparation = Preparation(fixture);
        File.AppendAllText(fixture.Archive, "substituted original bytes");
        using var output = new StringWriter();
        int observes = 0;

        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseCli.Run(
            ["release", "observe-nuget", preparation, fixture.Root, "-"], output,
            new(ObserveNuGet: (_, _, _) =>
            {
                observes++;
                throw new AssertFailedException("Substitution must fail before observation.");
            })));

        Assert.AreEqual(0, observes);
        Assert.AreEqual("", output.ToString());
    }

    private static string Preparation(NuGetReleaseTestFixture fixture) => fixture.Write(
        "preparation.json", fixture.Preparation, TransferJson.Default.ReleasePreparationResult);

    private static string Observation(NuGetReleaseTestFixture fixture, string name,
        ReleaseFileState state) => fixture.Write(name, fixture.Observe(state),
            TransferJson.Default.ReleaseObservationResult);

}
