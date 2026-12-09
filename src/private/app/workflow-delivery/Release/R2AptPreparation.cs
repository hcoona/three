using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Release;

internal static partial class R2AptPreparation
{
    internal const string Unit = R2AptRepository.Package;
    internal const string Destination = "r2-apt";
    internal const string Definition = "dotnet/r2-apt-v1";
    internal static readonly string[] Required =
        ["native-input", "build", "package", "contents", "clean-consumer", "original-bytes"];
    private static readonly string[] Scripts =
        ["build.py", "consume.sh", "postinst.sh", "prerm.sh", "postrm.sh"];

    internal static GithubReleaseUnit Admit(ReleaseSubject subject)
    {
        if (subject is not { Unit: Unit, Destination: Destination, Channel: "official" } ||
            !GitReader.IsCommitId(subject.Revision))
            throw new InvalidDataException("Unsupported R2 APT release request.");
        ReleasePolicy.RequireEligible(subject);
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease(subject.Unit);
        RequireDeclaration(subject, unit.Source, unit.EntryPoint);
        return unit;
    }

    private static void RequireDeclaration(ReleaseSubject subject, ReleaseUnitDeclaration unit,
        string entryPoint)
    {
        if (unit.SourcePath != subject.Declaration || unit.Id != subject.Unit ||
            !unit.AllowsChannel(subject.Channel, subject.DryRun) ||
            unit.Builds.Where(build => build.Definition == Definition).ToArray() is not
                [{ Id: "apt", Qualification: null } build] || build.EntryPoint != entryPoint ||
            build.Outputs.Length != R2AptRepository.Suites.Length ||
            !build.Outputs.ToHashSet().SetEquals(R2AptRepository.Suites.Select(
                suite => new ReleaseOutput(suite.Output, "primary-package", "deb-amd64"))))
            throw new InvalidDataException("Unsupported R2 APT package set.");
    }

    internal static string RequireVersion(ReleaseSubject subject, string version)
    {
        if (!AcceptedVersion().IsMatch(version) ||
            !subject.DryRun && !ReleaseChangelog.IsStableVersion(version))
            throw new InvalidDataException("R2 APT requires a supported upstream version.");
        if (!subject.DryRun && (!Version.TryParse(version, out Version? parsed) ||
            parsed <= new Version(1, 1, 0)))
            throw new InvalidDataException("R2 APT requires a stable version newer than 1.1.0.");
        return version;
    }

    internal static async Task<ReleasePreparationResult> PrepareAsync(
        ReleasePreparationRequest request, CancellationToken token)
    {
        ReleaseSubject subject = request.Subject;
        GithubReleaseUnit unit = Admit(subject);
        (string checkout, string scratch) = ReleaseQualification.RequireFreshScratch(
            request.Checkout, request.Scratch, "R2 APT requires absolute paths.",
            "R2 APT requires fresh external scratch.");
        var qualification = new ReleaseQualification(NativeProcess.ExecuteAsync, token);
        string product = Path.Combine(checkout, unit.ProductDirectory);
        string packaging = Path.Combine(product, "packaging", "deb");
        string publish = Path.Combine(scratch, "publish");
        string binary = Path.Combine(publish, Unit);
        string originals = Path.Combine(scratch, "packages");
        var native = new Dictionary<string, string>(StringComparer.Ordinal);
        var files = new List<ReleaseFile>();
        string version = "", informational = "", epoch = "";
        string? notes = null;
        Dictionary<string, string?> environment = ReleasePreparationContext.CreateHomeEnvironment(
            [], ReleasePreparationContext.GithubVersioningEnvironment(scratch, subject).Concat([
                ("GITHUB_TOKEN", null), ("GH_TOKEN", null), ("ACTIONS_RUNTIME_TOKEN", null),
                ("ACTIONS_ID_TOKEN_REQUEST_TOKEN", null), ("ACTIONS_ID_TOKEN_REQUEST_URL", null),
                ("AWS_ACCESS_KEY_ID", null), ("AWS_SECRET_ACCESS_KEY", null),
                ("AWS_SESSION_TOKEN", null), ("APT_SIGNING_PASSPHRASE", null),
                ("GITHUB_PATH", null), ("GITHUB_OUTPUT", null),
                ("GITHUB_STEP_SUMMARY", null), ("GITHUB_STATE", null), ("DOCKER_HOST", null),
                ("DOCKER_CONTEXT", null), ("DOCKER_CONFIG", Path.Combine(scratch, "docker")),
            ]), home: null);
        Task<NativeCommandResult> Run(NativeCommand command) =>
            qualification.RunAsync(command with { Environment = environment });

        await qualification.CheckAsync("native-input", async () =>
        {
            if (!OperatingSystem.IsLinux() ||
                System.Runtime.InteropServices.RuntimeInformation.OSArchitecture !=
                    System.Runtime.InteropServices.Architecture.X64)
                throw new InvalidDataException("R2 APT preparation requires Linux x64.");
            GitMaterialization bound = await GitMaterialization.BindAsync(checkout,
                subject.Revision, token);
            ReleaseUnitDeclaration committed = ReleaseUnitDeclarationReader.Read(
                await bound.ReadOptionalTextAsync(subject.Declaration, token) ??
                    throw new InvalidDataException("Missing committed APT release unit."),
                subject.Declaration);
            RequireDeclaration(subject, committed, unit.EntryPoint);
            await ReleasePreparationContext.RequireCommittedInputsAsync(bound,
                [unit.ProductDirectory + "/" + unit.EntryPoint,
                    unit.ProductDirectory + "/packages.lock.json",
                    .. Scripts.Select(name => unit.ProductDirectory + "/packaging/deb/" + name)],
                token);
            await ReleasePreparationContext.RequireCompleteHistoryAsync(checkout, Run);
            native["Sdk"] = await ReleasePreparationContext.RequirePinnedSdkAsync(
                bound, checkout, "dotnet", Run, token);
            await Run(new("dotnet", checkout, ["tool", "restore"], 300));
            using JsonDocument projection = JsonDocument.Parse((await Run(new("dotnet", product,
                ["nbgv", "get-version", "--format", "json"], 180))).Stdout);
            (string upstream, _) = GithubReleasePreparation.QualifyNative(subject, true,
                projection.RootElement);
            version = native["SemVer2"] = RequireVersion(subject, upstream);
            informational = projection.RootElement.GetProperty("AssemblyInformationalVersion")
                .GetString() ??
                throw new InvalidDataException("Missing native informational version.");
            epoch = (await Run(new("git", checkout,
                ["show", "-s", "--format=%ct", subject.Revision], 30))).Stdout.Trim();
            if (!long.TryParse(epoch, NumberStyles.None, CultureInfo.InvariantCulture, out _))
                throw new InvalidDataException("Missing source commit timestamp.");
            string changelog = unit.ProductDirectory + "/CHANGELOG.md";
            notes = ReleaseChangelog.ExtractNbgv(
                await bound.ReadOptionalTextAsync(changelog, token) ??
                throw new InvalidDataException("Missing committed changelog."), version,
                subject.Revision, changelog, subject.DryRun, projection.RootElement);
        });
        await qualification.CheckAsync("build", async () =>
        {
            Directory.CreateDirectory(publish);
            // The managed PDB path feeds the NativeAOT debug-link checksum. A
            // fixed mapping makes independent checkout roots produce the same
            // executable and DEBs without discarding debug information.
            NativeCommandResult result = await Run(PublishCommand(checkout, product,
                unit.EntryPoint, publish, environment));
            PortableArchivePreparation.RequirePublishedVersion(result.Stdout, informational,
                subject.Revision);
        });
        await qualification.CheckAsync("package", async () =>
        {
            Directory.CreateDirectory(originals);
            foreach (AptSuite suite in R2AptRepository.Suites)
            {
                ReleaseFile file = suite.Package(version);
                await Run(new("python3", product, [Path.Combine(packaging, "build.py"),
                    "--executable", binary, "--suite", suite.Codename, "--version", file.Version,
                    "--epoch", epoch, "--output", originals], 240));
                (long size, string digest) = await OwnedFile.MeasureAsync(Path.Combine(scratch,
                    file.Path), token);
                files.Add(file with { Size = size, Sha256 = digest });
            }
        });
        await qualification.CheckAsync("contents", async () =>
        {
            (long, string) binaryIdentity = await OwnedFile.MeasureAsync(binary, token);
            foreach (ReleaseFile file in files)
            {
                string path = Path.Combine(scratch, file.Path);
                foreach ((string field, string expected) in new[]
                    { ("Package", Unit), ("Architecture", "amd64"), ("Version", file.Version) })
                {
                    if ((await Run(new("dpkg-deb", scratch, ["--field", path, field], 30)))
                        .Stdout.Trim() != expected)
                        throw new InvalidDataException("Debian field differs from the coordinate.");
                }
                string extracted = Path.Combine(scratch, "extracted", file.Output);
                Directory.CreateDirectory(extracted);
                await Run(new("dpkg-deb", scratch, ["--extract", path, extracted], 90));
                if (await OwnedFile.MeasureAsync(Path.Combine(extracted, "usr", "bin", Unit), token)
                    != binaryIdentity)
                    throw new InvalidDataException("Debian executable bytes differ.");
            }
        });
        await qualification.CheckAsync("clean-consumer", async () =>
        {
            foreach (ReleaseFile file in files)
            {
                AptSuite suite = R2AptRepository.Suites.Single(
                    candidate => candidate.Output == file.Output);
                await Run(new("bash", product, [Path.Combine(packaging, "consume.sh"),
                    Path.Combine(scratch, file.Path), suite.Codename, file.Version], 600));
            }
        });
        await qualification.CheckAsync("original-bytes", async () =>
        {
            foreach (ReleaseFile file in files)
                await OwnedFile.VerifyAsync(Path.Combine(scratch, file.Path),
                    file.Size, file.Sha256, "Debian original changed after installation.", token);
        });
        return new(new(subject, qualification.Errors.Length == 0 ? [.. files] : [], Required,
            qualification.Checks, ReleaseNotes: notes), native, qualification.Commands,
            qualification.Errors);
    }

    internal static NativeCommand PublishCommand(string checkout, string product, string entryPoint,
        string publish, IReadOnlyDictionary<string, string?> environment)
    {
        string root = Path.TrimEndingDirectorySeparator(checkout);
        if (root.IndexOfAny([',', ';', '=', '%']) >= 0)
            throw new InvalidDataException("APT checkout path cannot be represented in PathMap.");
        NativeCommand command = PortableArchivePreparation.PublishCommand(
            product, entryPoint, "linux-x64", publish, environment);
        return command with { Arguments = [.. command.Arguments, $"-p:PathMap={root}=/_"] };
    }

    [GeneratedRegex(@"\A[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9]+(?:\.[a-zA-Z0-9]+)*)?\z",
        RegexOptions.CultureInvariant)]
    private static partial Regex AcceptedVersion();
}
