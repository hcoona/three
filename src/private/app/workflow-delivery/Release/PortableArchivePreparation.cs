using System.Buffers.Binary;
using System.Formats.Tar;
using System.IO.Compression;
using System.Reflection.PortableExecutable;
using System.Runtime.InteropServices;
using System.Text.Json;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Release;

internal sealed record PortableReleasePlan(PortableReleaseSubject Subject, string Version,
    string InformationalVersion, bool PublicRelease, string Sdk, string? Notes);

internal static class PortableArchivePreparation
{
    internal static readonly string[] Required = ["native-input", "portable-join"];
    private static readonly string[] ConsumerEnvironment = ["PATH", "SystemRoot", "WINDIR",
        "TMP", "TEMP"];

    internal static async Task<PortableReleasePlan> PlanAsync(PortableReleaseSubject subject,
        GithubReleaseUnit unit, string checkout, string scratch, CancellationToken token)
    {
        GitMaterialization bound = await GitMaterialization.BindAsync(
            checkout, subject.Revision, token);
        await RequireInputsAsync(bound, unit, token);
        var qualification = new ReleaseQualification(NativeProcess.ExecuteAsync, token);
        Dictionary<string, string?> environment = NativeEnvironment(subject, scratch);
        Task<NativeCommandResult> Run(NativeCommand command) =>
            qualification.RunAsync(command with { Environment = environment });
        await ReleasePreparationContext.RequireCompleteHistoryAsync(checkout, Run);
        string sdk = await ReleasePreparationContext.RequirePinnedSdkAsync(
            bound, checkout, "dotnet", Run, token);
        await Run(new("dotnet", checkout, ["tool", "restore"], 300));
        string product = Path.Combine(checkout, unit.ProductDirectory);
        using JsonDocument json = JsonDocument.Parse((await Run(new("dotnet", product,
            ["nbgv", "get-version", "--format", "json"], 180))).Stdout);
        var versionSubject = new ReleaseSubject(subject.Revision, subject.SelectedRef, subject.Unit,
            subject.Declaration, subject.Channel, "", subject.DryRun);
        (string version, bool publicRelease) =
            GithubReleasePreparation.QualifyNative(versionSubject, subject.Channel == "official",
                json.RootElement);
        string informational = json.RootElement.GetProperty("AssemblyInformationalVersion")
            .GetString() ?? throw new InvalidDataException("Missing native informational version.");
        if (string.IsNullOrWhiteSpace(informational))
            throw new InvalidDataException("Missing native informational version.");
        string changelog = unit.ProductDirectory + "/CHANGELOG.md";
        string? notes = await bound.ReadOptionalTextAsync(changelog, token) is { } content
            ? ReleaseChangelog.Extract(content, version, subject.Revision, changelog)
            : null;
        if (subject.Channel == "official" && notes is null)
            throw new InvalidDataException("Official portable preparation requires release notes.");
        return new(subject, version, informational, publicRelease, sdk, notes);
    }

    internal static async Task<PortableReleasePart> PrepareAsync(PortableReleasePlan plan,
        GithubReleaseUnit unit, string rid, string checkout, string scratch, string originals,
        CancellationToken token)
    {
        PortableAssetsQualification recipe = unit.Portable ??
            throw new InvalidDataException("Missing portable archive recipe.");
        RequireRunner(rid);
        PortableReleasePlan actual = await PlanAsync(plan.Subject, unit, checkout, scratch, token);
        if (actual != plan)
            throw new InvalidDataException(
                "Portable producer projection differs from the release plan.");
        ReleaseFile output = unit.PortableOutput(rid, plan.Version);
        var qualification = new ReleaseQualification(async (command, cancellation) =>
        {
            if (rid != "osx-x64")
                return await NativeProcess.ExecuteAsync(command, cancellation);
            string classicLog = Path.Combine(scratch, "classic-linker.log");
            var classic = command with
            {
                Arguments = [.. command.Arguments, $"-flp:LogFile={classicLog};Verbosity=normal"],
            };
            NativeCommandResult result = await NativeProcess.ExecuteAsync(classic, cancellation);
            if (result.Succeeded && result.Error is null)
                return result;
            ShowLinkerDiagnostics(classicLog, result);
            string defaultLog = Path.Combine(scratch, "default-linker.log");
            var withDefaultLinker = command with
            {
                Arguments = [.. command.Arguments, "-p:UseLdClassicXCodeLinker=false",
                    $"-flp:LogFile={defaultLog};Verbosity=normal"],
            };
            result = await NativeProcess.ExecuteAsync(withDefaultLinker, cancellation);
            ShowLinkerDiagnostics(defaultLog, result);
            return result;
        }, token);

        static void ShowLinkerDiagnostics(string log, NativeCommandResult result)
        {
            Console.Error.WriteLine($"{Path.GetFileName(log)} diagnostic exit {result.ExitCode}: {result.Error}");
            if (!File.Exists(log))
                return;
            foreach (string line in File.ReadLines(log).Where(line =>
                         line.Contains("error", StringComparison.OrdinalIgnoreCase) ||
                         line.Contains("ld:", StringComparison.OrdinalIgnoreCase) ||
                         line.Contains("Killed", StringComparison.OrdinalIgnoreCase)).TakeLast(20))
                Console.Error.WriteLine(line);
        }
        string product = Path.Combine(checkout, unit.ProductDirectory);
        string published = Directory.CreateDirectory(Path.Combine(scratch, "publish")).FullName;
        string stage = Directory.CreateDirectory(Path.Combine(scratch, "stage")).FullName;
        string archive = Path.Combine(originals, output.Name);
        string executable = recipe.Executable + (rid == "win-x64" ? ".exe" : "");
        Dictionary<string, string?> environment = NativeEnvironment(plan.Subject, scratch);
        await qualification.CheckAsync("publish", async () =>
        {
            NativeCommandResult result = await qualification.RunAsync(new("dotnet", product,
                ["publish", unit.EntryPoint, "-c", "Release", "-r", rid, "--self-contained", "true",
                    "-p:PublishAot=true", "-p:RestoreLockedMode=true",
                    "-p:GitVersionBaseDirectory=" + product,
                    "-getProperty:AssemblyInformationalVersion,GitCommitId", "-o", published],
                2400,
                environment));
            RequirePublishedVersion(result.Stdout, plan.InformationalVersion,
                plan.Subject.Revision);
            string native = Path.Combine(published, executable);
            OwnedFile.RequireExists(native);
            RequireExecutable(native, rid);
            File.Copy(native, Path.Combine(stage, executable));
            foreach (string relative in Payload(recipe, rid))
            {
                string target = Path.Combine(stage, relative);
                Directory.CreateDirectory(Path.GetDirectoryName(target)!);
                File.Copy(Path.Combine(product, relative), target, overwrite: false);
            }
            CreateArchive(stage, archive, output.Kind, executable);
        });
        var facts = (Size: 0L, Sha256: "");
        string consumer = Path.Combine(scratch, "consumer");
        await qualification.CheckAsync("contents", async () =>
        {
            Directory.CreateDirectory(consumer);
            if (output.Kind == "portable-zip")
                ZipFile.ExtractToDirectory(archive, consumer);
            else
            {
                using FileStream stream = File.OpenRead(archive);
                using var gzip = new GZipStream(stream, CompressionMode.Decompress);
                TarFile.ExtractToDirectory(gzip, consumer, overwriteFiles: false);
            }
            string[] expected = RelativeFiles(stage);
            if (!RelativeFiles(consumer).SequenceEqual(expected) ||
                expected.Any(path => OwnedFile.Measure(Path.Combine(stage, path)) !=
                    OwnedFile.Measure(Path.Combine(consumer, path))))
                throw new InvalidDataException(
                    "Portable archive differs from its qualified payload.");
            facts = await OwnedFile.MeasureAsync(archive, token);
        });
        await qualification.CheckAsync("clean-consumer", async () =>
        {
            string program = Path.Combine(consumer, executable);
            if (!OperatingSystem.IsWindows() &&
                !File.GetUnixFileMode(program).HasFlag(UnixFileMode.UserExecute))
                throw new InvalidDataException("Portable program lost its executable mode.");
            var permitted = new Dictionary<string, string?>(StringComparer.Ordinal);
            foreach (string variable in ConsumerEnvironment)
                permitted[variable] = Environment.GetEnvironmentVariable(variable);
            NativeCommandResult result = await NativeProcess.ExecuteAsync(new(program, consumer,
                [], 30, permitted, InheritEnvironment: false, CloseStandardInput: true), token);
            if (result.Termination != NativeTermination.Exited ||
                result.ExitCode != recipe.SmokeExitCode || result.Error is not null)
                throw new InvalidDataException(
                    "Extracted portable program did not pass its smoke run.");
            await OwnedFile.VerifyAsync(archive, facts.Size, facts.Sha256,
                "Portable original changed after clean consumption.", token);
        });
        if (qualification.Errors.Length != 0)
            throw new InvalidDataException(string.Join(Environment.NewLine, qualification.Errors));
        return new(plan.Subject, rid, output with { Size = facts.Size, Sha256 = facts.Sha256 },
            qualification.Checks);
    }

    internal static async Task<ReleasePreparationResult> JoinAsync(ReleaseSubject subject,
        PortableReleasePlan plan, GithubReleaseUnit unit,
        IReadOnlyList<PortableReleaseDelivery> parts, string originals, CancellationToken token)
    {
        var expected = GithubReleaseUnit.PortableRids.ToDictionary(rid => rid,
            rid => unit.PortableOutput(rid, plan.Version), StringComparer.Ordinal);
        ReleaseFile[] files = await PortableReleaseJoin.JoinAsync(plan.Subject, expected, parts,
            originals, token);
        var native = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["name"] = unit.Id,
            ["version"] = plan.Version,
            ["commit"] = subject.Revision,
            ["tag"] = GithubReleaseUnit.Tag(subject, plan.Version),
            ["sdk"] = plan.Sdk,
            ["public-release"] = plan.PublicRelease ? "true" : "false",
        };
        return new(new(subject, files, Required,
            [.. Required.Select(check => new ReleaseCheck(check, ReleaseCheckStatus.Passed))],
            plan.Notes), native, [], []);
    }

    private static async Task RequireInputsAsync(GitMaterialization bound, GithubReleaseUnit unit,
        CancellationToken token)
    {
        PortableAssetsQualification recipe = unit.Portable ??
            throw new InvalidDataException("Missing portable archive recipe.");
        await ReleasePreparationContext.RequireCommittedInputsAsync(bound,
            ["global.json", ".config/dotnet-tools.json", unit.Declaration,
                unit.ProductDirectory + "/" + unit.EntryPoint,
                unit.ProductDirectory + "/version.json",
                unit.ProductDirectory + "/packages.lock.json",
                .. recipe.Payload.Concat(recipe.LinuxPayload)
                    .Select(path => unit.ProductDirectory + "/" + path)], token);
    }

    internal static void RequirePublishedVersion(string output, string expected, string revision)
    {
        using JsonDocument document = JsonDocument.Parse(output);
        JsonElement properties = document.RootElement.GetProperty("Properties");
        if (properties.GetProperty("AssemblyInformationalVersion").GetString() != expected ||
            properties.GetProperty("GitCommitId").GetString() != revision)
            throw new InvalidDataException("Native publish version differs from the Release plan.");
    }

    private static Dictionary<string, string?> NativeEnvironment(PortableReleaseSubject subject,
        string scratch) => ReleasePreparationContext.CreateHomeEnvironment([], [
            ("GITHUB_TOKEN", null), ("GH_TOKEN", null), ("ACTIONS_ID_TOKEN_REQUEST_TOKEN", null),
            ("ACTIONS_ID_TOKEN_REQUEST_URL", null), ("GITHUB_ACTIONS", "true"),
            ("ACTIONS_RUNTIME_TOKEN", null), ("GITHUB_OUTPUT", null), ("GITHUB_PATH", null),
            ("GITHUB_STEP_SUMMARY", null), ("GITHUB_STATE", null),
            ("GITHUB_REF", subject.SelectedRef), ("GITHUB_SHA", subject.Revision),
            ("GITHUB_ENV", Path.Combine(scratch, "nbgv-environment")),
            ("DOTNET_CLI_TELEMETRY_OPTOUT", "1")], home: null);

    private static IEnumerable<string> Payload(PortableAssetsQualification recipe, string rid) =>
        rid.StartsWith("linux-", StringComparison.Ordinal)
            ? recipe.Payload.Concat(recipe.LinuxPayload) : recipe.Payload;

    private static string[] RelativeFiles(string root) => [.. Directory.GetFiles(root, "*",
        SearchOption.AllDirectories).Select(file => OwnedPath.RelativeWithin(root, file,
            "Portable payload escapes its root.")).Order(StringComparer.Ordinal)];

    private static void CreateArchive(string root, string archive, string kind, string executable)
    {
        string[] names = RelativeFiles(root);
        OwnedPath.RequireArchiveNames(names);
        using FileStream stream = new(archive, FileMode.CreateNew, FileAccess.Write);
        if (kind == "portable-zip")
        {
            using var zip = new ZipArchive(stream, ZipArchiveMode.Create);
            foreach (string name in names)
            {
                ZipArchiveEntry entry = zip.CreateEntry(name, CompressionLevel.Optimal);
                entry.LastWriteTime = new(1980, 1, 1, 0, 0, 0, TimeSpan.Zero);
                using Stream target = entry.Open();
                using FileStream source = File.OpenRead(Path.Combine(root, name));
                source.CopyTo(target);
            }
            return;
        }

        using var gzip = new GZipStream(stream, CompressionLevel.Optimal);
        using var tar = new TarWriter(gzip, TarEntryFormat.Ustar);
        foreach (string name in names)
        {
            using FileStream source = File.OpenRead(Path.Combine(root, name));
            var entry = new UstarTarEntry(TarEntryType.RegularFile, name)
            {
                DataStream = source,
                ModificationTime = DateTimeOffset.UnixEpoch,
                Mode = UnixFileMode.UserRead | UnixFileMode.UserWrite |
                    UnixFileMode.GroupRead | UnixFileMode.OtherRead,
            };
            if (name == executable)
                entry.Mode |= UnixFileMode.UserExecute | UnixFileMode.GroupExecute |
                    UnixFileMode.OtherExecute;
            tar.WriteEntry(entry);
        }
    }

    private static void RequireRunner(string rid)
    {
        var arch = RuntimeInformation.ProcessArchitecture;
        if (!GithubReleaseUnit.PortableRids.Contains(rid, StringComparer.Ordinal) ||
            arch != (rid.EndsWith("-arm64", StringComparison.Ordinal)
                ? Architecture.Arm64 : Architecture.X64) ||
            !(rid.StartsWith("linux-", StringComparison.Ordinal) && OperatingSystem.IsLinux() ||
              rid.StartsWith("osx-", StringComparison.Ordinal) && OperatingSystem.IsMacOS() ||
              rid == "win-x64" && OperatingSystem.IsWindows()))
            throw new InvalidDataException("Portable producer must execute on its native target.");
    }

    private static void RequireExecutable(string path, string rid)
    {
        using FileStream stream = File.OpenRead(path);
        if (rid == "win-x64")
        {
            using var pe = new PEReader(stream);
            if (pe.PEHeaders.CoffHeader.Machine != Machine.Amd64 || pe.HasMetadata)
                throw new InvalidDataException("Expected an x64 native PE executable.");
            return;
        }
        Span<byte> header = stackalloc byte[20];
        stream.ReadExactly(header);
        uint magic = BinaryPrimitives.ReadUInt32LittleEndian(header);
        bool arm = rid.EndsWith("-arm64", StringComparison.Ordinal);
        bool valid = rid.StartsWith("linux-", StringComparison.Ordinal)
            ? magic == 0x464c457f && header[4] == 2 && header[5] == 1 &&
                BinaryPrimitives.ReadUInt16LittleEndian(header[18..]) == (arm ? 183 : 62)
            : magic == 0xfeedfacf &&
                BinaryPrimitives.ReadUInt32LittleEndian(header[4..]) ==
                    (arm ? 0x0100000c : 0x01000007);
        if (!valid) throw new InvalidDataException("Unexpected native portable executable format.");
    }
}
