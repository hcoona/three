using System.Security;
using System.Text.Json;
using NuGet.Commands;
using NuGet.ProjectModel;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

internal sealed record DotNetReadFiles(string Assembly, string Wrapper, string Request,
    string Response, int DeadlineSeconds);
internal sealed record DotNetReleaseVariant(string Runtime, string? PortableVersionDirectory,
    bool UseExplicitRuntime = false, string? RestoreConfigFile = null, bool SelfContained = false);
internal sealed record DotNetBoundNode(string Project, DotNetGraphNode Native,
    string[] OwnedPaths);
internal sealed record DotNetBoundInput(string? Path, DotNetGraphInput Native);
internal sealed record DotNetVersionScope(NbgvInputs Version, string[] Consumers, string[] Paths);
internal sealed record DotNetEndpointFacts(GitRevision Revision, DotNetGraphResponse Graph,
    DotNetBoundNode[] Nodes, DotNetBoundInput[] Inputs, DotNetVersionScope[] Versions);

// The caller owns prepared checkouts, the complete task distribution, and scratch lifetime.
// Ordinary CI reads prepared restore state. Release discovery prepares its own locked variant.
internal sealed class DotNetRepositoryReader
{
    private static readonly StringComparer PhysicalPaths = OperatingSystem.IsWindows()
        ? StringComparer.OrdinalIgnoreCase : StringComparer.Ordinal;
    private static readonly HashSet<string> EvaluationRoles = new(StringComparer.Ordinal)
    {
        "Project", "Import", "Compile", "EmbeddedResource", "Content", "None",
        "ResolvedFileToPublish",
        "AdditionalFiles", "Analyzer", "EditorConfigFiles", "GlobalAnalyzerConfigFiles",
        "PotentialEditorConfigFiles", "ApplicationDefinition", "Page", "Resource",
        "SplashScreen", "Manifest", "ApplicationIcon", "ApplicationManifest",
        "Win32Manifest", "Win32Resource", "Win32Icon", "AppConfig", "AppConfigForCompiler",
        "CodeAnalysisRuleSet", "AssemblyOriginatorKeyFile", "ReferenceHintPath",
            "SdkConfigurationCandidate",
        "ConfigurationCandidate", "RestoreLockCandidate", "CentralPackageConfiguration",
    };
    internal GitMaterialization Checkout { get; }
    private readonly DotNetReadFiles files;
    private readonly string entryProject;
    private readonly string entryPath;
    private readonly DotNetReleaseVariant? release;
    private readonly string? releaseArtifacts;
    private readonly Func<NativeCommand, CancellationToken, Task<NativeCommandResult>> query;
    private readonly Dictionary<string, GitEntry> coordinates = new(PhysicalPaths);

    internal DotNetRepositoryReader(GitMaterialization checkout, DotNetReadFiles files,
        Func<NativeCommand, CancellationToken, Task<NativeCommandResult>>? query = null,
        string entryProject = "dirs.proj", DotNetReleaseVariant? release = null)
    {
        Checkout = checkout;
        this.files = files;
        if (release is null && entryProject is not ("dirs.proj" or
                DotNetTaskHost.ControlProject) || release is not null &&
            (!entryProject.EndsWith(".csproj", StringComparison.Ordinal) ||
                Path.IsPathRooted(entryProject)))
            throw new InvalidDataException("Unsupported native graph entry.");
        this.release = release;
        releaseArtifacts = release is null ? null : files.Response + ".artifacts";
        this.entryProject = entryProject;
        entryPath = Path.GetFullPath(entryProject, checkout.Root);
        this.query = query ?? NativeProcess.ExecuteAsync;
        foreach (GitEntry entry in checkout.Revision.Entries)
            if (!coordinates.TryAdd(Path.GetFullPath(Path.Combine(checkout.Root, entry.Path)),
                    entry))
                throw Unavailable("GitCoordinate", "Ambiguous physical Git coordinate: "
                    + entry.Path);
    }

    internal async Task<DotNetEndpointFacts> ReadEndpointAsync(CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        RequireFile(entryPath, "Entry");
        if (new[] { files.Assembly, files.Wrapper, files.Request, files.Response }
            .Any(path => !Path.IsPathFullyQualified(path)) || files.DeadlineSeconds <= 0 ||
            !File.Exists(files.Assembly))
            throw Unavailable("Invocation", "Complete task distribution/scratch is unavailable.");
        var globals = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["Configuration"] = release is null ? "Debug" : "Release",
            ["ContinuousIntegrationBuild"] = "true",
            ["RestoreLockedMode"] = "true",
        };
        if (release is { } variant &&
            (variant.UseExplicitRuntime || variant.PortableVersionDirectory is not null))
            globals["RuntimeIdentifier"] = variant.Runtime;
        if (release?.SelfContained == true) globals["SelfContained"] = "true";
        if (release?.PortableVersionDirectory is { } directory)
        {
            globals["PublishAot"] = "true";
            globals["SelfContained"] = "true";
            globals["GitVersionBaseDirectory"] = Path.GetFullPath(directory, Checkout.Root);
        }
        Dictionary<string, string?>? environment = null;
        if (releaseArtifacts is { } artifacts)
        {
            environment = new(StringComparer.Ordinal)
            {
                ["ArtifactsPath"] = artifacts,
                // Preserve the recipe's normal per-project exclusions for ordinary outputs.
                ["DefaultItemExcludes"] = "obj/**;bin/**",
            };
            await PrepareReleaseAssetsAsync(artifacts, globals, environment, token);
        }
        var request = new DotNetGraphRequest(Checkout.Revision.Commit, Checkout.Root, entryPath,
            globals, files.Response, coordinates.Keys.ToArray(), releaseArtifacts);
        await using (var output = new FileStream(files.Request, FileMode.CreateNew,
                         FileAccess.Write, FileShare.None))
            await JsonSerializer.SerializeAsync(output, request,
                DotNetNativeJson.Default.DotNetGraphRequest, token);
        string wrapper = $"""
            <Project>
              <UsingTask TaskName="WorkflowDelivery.Repository.DotNetGraphTask"
                         AssemblyFile="{SecurityElement.Escape(files.Assembly)}" />
              <Target Name="Read">
                <WorkflowDelivery.Repository.DotNetGraphTask
                    RequestFile="{SecurityElement.Escape(files.Request)}" />
              </Target>
            </Project>
            """;
        await using (var output = new FileStream(files.Wrapper, FileMode.CreateNew,
                         FileAccess.Write, FileShare.None))
        await using (var writer = new StreamWriter(output))
            await writer.WriteAsync(wrapper.AsMemory(), token);
        NativeCommandResult result = await query(new("dotnet", Checkout.Root,
            ["msbuild", DotNetCli.DisableBuildServers, files.Wrapper, "-nologo",
                "-noAutoResponse", "-target:Read"],
            files.DeadlineSeconds, environment), token);
        token.ThrowIfCancellationRequested();
        if (!result.Succeeded)
            throw Unavailable("Invocation", "Native graph query failed: " +
                NativeDiagnostic.Describe(result, includeStdout: true));
        await using var response = File.OpenRead(files.Response);
        DotNetGraphResponse graph = await JsonSerializer.DeserializeAsync(response,
            DotNetNativeJson.Default.DotNetGraphResponse, token)
            ?? throw Unavailable("Response", "Missing native graph response.");
        return BindEndpoint(graph, token);
    }

    private async Task PrepareReleaseAssetsAsync(string artifacts,
        Dictionary<string, string> globals, IReadOnlyDictionary<string, string?> environment,
        CancellationToken token)
    {
        if (IsInside(artifacts) || Directory.Exists(artifacts) || File.Exists(artifacts))
            throw Unavailable("ReleaseRestore", "Release restore requires fresh external state.");
        RequireUnlinkedRestorePath(artifacts);
        Directory.CreateDirectory(artifacts);
        string[] properties = [.. globals.Select(pair =>
            $"-property:{pair.Key}={pair.Value}")];
        string? configuration = release?.RestoreConfigFile is { } config
            ? Path.GetFullPath(config, Checkout.Root) : null;
        if (configuration is not null)
        {
            RequireFile(configuration, "ReleaseRestoreConfiguration");
            properties = [.. properties, "-property:RestoreConfigFile=" + configuration];
        }
        string graphPath = Path.Combine(artifacts, "restore-graph.json");
        properties = [.. properties, "-property:RestoreGraphOutputPath=" + graphPath];
        // Keep the native globals identical while checking the graph and restoring it.
        await RunAsync("GenerateRestoreGraphFile");
        DependencyGraphSpec graph = DependencyGraphSpec.Load(graphPath);
        if (graph.Projects.Count == 0)
            throw Unavailable("ReleaseRestore", "Native release restore graph is empty.");
        var outputs = new HashSet<string>(PhysicalPaths);
        foreach (PackageSpec project in graph.Projects)
        {
            RequireFile(project.FilePath, "ReleaseRestoreProject");
            RequireFile(PackagesLockFileUtilities.GetNuGetLockFilePath(project),
                "ReleaseRestoreLock");
            if (project.RestoreMetadata is not { OutputPath: { } output })
                throw Unavailable("ReleaseRestoreOutput", "Native restore output is missing.");
            string full = Path.TrimEndingDirectorySeparator(Absolute(output));
            if (PhysicalPaths.Equals(full, artifacts) || !OwnedPath.Within(full, artifacts) ||
                !outputs.Add(full))
                throw Unavailable("ReleaseRestoreOutput",
                    "Native restore requires a distinct output inside this variant's scratch: " +
                    output);
            RequireUnlinkedRestorePath(full);
            if (configuration is not null &&
                !project.RestoreMetadata.ConfigFilePaths.SequenceEqual([configuration],
                    PhysicalPaths))
                throw Unavailable("ReleaseRestoreConfiguration",
                    "Native restore did not use the recipe's explicit NuGet configuration.");
        }
        await RunAsync("Restore");

        async Task RunAsync(string target)
        {
            NativeCommandResult result = await query(new("dotnet", Checkout.Root,
                ["msbuild", DotNetCli.DisableBuildServers, entryPath, "-nologo",
                    "-noAutoResponse", "-target:" + target, .. properties],
                files.DeadlineSeconds, environment), token);
            token.ThrowIfCancellationRequested();
            if (!result.Succeeded)
                throw Unavailable("ReleaseRestore", $"{target} for {entryProject}: " +
                    NativeDiagnostic.Describe(result with { Stdout = RestoreOutput(result.Stdout) },
                        includeStdout: true));
        }
    }

    // NuGet may repeat the MSBuild error prefix on every stack frame. If the normal
    // tail would lose the first error, share its budget between that error and the end.
    private static string RestoreOutput(string stdout)
    {
        const int limit = NativeDiagnostic.TailLength;
        const string gap = "\n[truncated]\n";
        ReadOnlySpan<char> text = stdout.AsSpan().Trim();
        if (text.Length <= limit) return stdout;
        int error = text.IndexOf(": error ", StringComparison.OrdinalIgnoreCase);
        if (error < 0 || error >= text.Length - limit) return stdout;

        int start = text[..error].LastIndexOf('\n') + 1;
        if (error - start >= limit / 4) start = error + 2;
        int end = start + limit / 2;
        if (char.IsHighSurrogate(text[end - 1])) end--;
        int tail = text.Length - (limit / 2 - gap.Length);
        if (char.IsLowSurrogate(text[tail])) tail++;
        return string.Concat(text[start..end], gap, text[tail..]);
    }

    private void RequireUnlinkedRestorePath(string path)
    {
        // Walk ancestors before restoring. A junction, symlink (including a dangling link),
        // or a redirected scratch parent can defeat a purely lexical containment check.
        for (DirectoryInfo? directory = new(path); directory is not null;
             directory = directory.Parent)
        {
            FileAttributes attributes;
            try { attributes = File.GetAttributes(directory.FullName); }
            catch (FileNotFoundException) { continue; }
            catch (DirectoryNotFoundException) { continue; }
            if ((attributes & FileAttributes.ReparsePoint) != 0 ||
                (attributes & FileAttributes.Directory) == 0)
                throw Unavailable("ReleaseRestoreOutput",
                    "Native restore output crosses a link or non-directory: " +
                    directory.FullName);
        }
    }

    internal DotNetEndpointFacts BindEndpoint(DotNetGraphResponse graph,
        CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        if (graph.Revision != Checkout.Revision.Commit ||
            !PhysicalPaths.Equals(Absolute(graph.Root), Checkout.Root) ||
            !PhysicalPaths.Equals(Absolute(graph.Entry), entryPath))
            throw Unavailable("Response", "Different native revision/root/traversal.");
        RequireFile(graph.Entry, "Entry");
        if (graph.Nodes is null || graph.Edges is null || graph.Inputs is null ||
            graph.Nodes.Length == 0)
            throw Unavailable("Response", "Missing native node/edge/input arrays.");
        var nodes = new Dictionary<(string Project, string Globals), DotNetBoundNode>(
            new NativeIdentityComparer());
        foreach (DotNetGraphNode node in graph.Nodes)
        {
            if (node is null || node.Identity is null || node.Dimension is null ||
                node.OwnedPaths is null || node.TargetFrameworks is null ||
                node.RuntimeIdentifiers is null ||
                node.Dimension.Configuration != (release is null ? "Debug" : "Release") ||
                node.Dimension.TargetFramework is null ||
                node.Dimension.RuntimeIdentifier is null ||
                node.VersionBaseDirectory is null ||
                node.TestCapability is not ("None" or "MTP" or "VSTest"))
                throw Unavailable("Node", "Incomplete native node.");
            string project = RequireFile(node.Identity.Project, "Project");
            bool traversal = PhysicalPaths.Equals(Absolute(node.Identity.Project),
                Absolute(graph.Entry));
            if (!traversal && !new[] { ".csproj", ".fsproj", ".vbproj" }.Contains(
                    Path.GetExtension(project), StringComparer.OrdinalIgnoreCase))
                throw Unavailable("Project", "Unsupported native project kind.", node.Identity);
            if (traversal && entryProject == "dirs.proj" && node.OwnedPaths.Length != 0)
                throw Unavailable("Ownership", "Traversal cannot own a root region.",
                    node.Identity);
            var bound = new DotNetBoundNode(project, node, node.OwnedPaths.Select(path =>
                RequireFile(path, "Ownership")).Distinct(StringComparer.Ordinal).ToArray());
            var key = Key(node.Identity);
            if (!node.Identity.Globals.Any(pair =>
                    string.Equals(pair.Key, "Configuration", StringComparison.OrdinalIgnoreCase) &&
                    pair.Value == node.Dimension.Configuration))
                throw Unavailable("Node", "Different native operation configuration.",
                    node.Identity);
            if (!nodes.TryAdd(key, bound))
                throw Unavailable("Node", "Duplicate complete native identity.", node.Identity);
        }
        if (!nodes.Values.Any(node => node.Project == entryProject &&
                (release is null || node.Native.Dimension.RuntimeIdentifier == release.Runtime)))
            throw Unavailable("Entry", "Native entry or required release runtime is absent.");
        foreach (DotNetGraphEdge edge in graph.Edges)
        {
            if (edge is null) throw Unavailable("Edge", "Missing native edge.");
            Resolve(edge.Consumer);
            Resolve(edge.Dependency);
        }
        var inputs = new List<DotNetBoundInput>();
        var classifications = new Dictionary<((string Project, string Globals) Consumer,
            string Path, string Role, string Stage), DotNetInputProvider?>();
        foreach (DotNetGraphInput input in graph.Inputs)
        {
            if (input is null) throw Unavailable("Input", "Missing native input.");
            Resolve(input.Consumer);
            if (!(input.Stage == "Evaluation" && EvaluationRoles.Contains(input.Role)) &&
                !(input.Stage == "LockedRestore" && input.Role is "RestoreAssets" or
                    "RestoreLock" or "RestoreConfiguration"))
                throw Unavailable(input.Role, "Unsupported native role/stage: " + input.Stage,
                    input.Consumer);
            string absolute = Absolute(input.Path);
            string? path;
            if (coordinates.ContainsKey(absolute)) path = RequireFile(absolute, input.Role);
            else if (IsCandidate(input.Role) && IsInside(absolute))
            {
                if (File.Exists(absolute) || Directory.Exists(absolute))
                    throw Unavailable(input.Role, "Uncommitted source is not absence: " + absolute,
                        input.Consumer);
                path = Relative(absolute);
            }
            else if (IsCandidate(input.Role) && !File.Exists(absolute) &&
                !Directory.Exists(absolute))
                path = null;
            else
            {
                ValidateProvider(input);
                path = null;
            }
            var key = (Key(input.Consumer), absolute, input.Role, input.Stage);
            if (classifications.TryGetValue(key, out DotNetInputProvider? previous) &&
                previous != input.Provider)
                throw Unavailable(input.Role, "Conflicting native input classification.",
                    input.Consumer);
            classifications[key] = input.Provider;
            inputs.Add(new(path, input));
        }
        foreach (DotNetBoundNode node in nodes.Values)
            if (!inputs.Any(input => input.Native.Role == "Project" &&
                new NativeIdentityComparer().Equals(Key(input.Native.Consumer),
                    Key(node.Native.Identity)) &&
                input.Path == node.Project))
                throw Unavailable("Project", "Native project input is absent.",
                    node.Native.Identity);

        var versions = new List<DotNetVersionScope>();
        foreach (var group in nodes.Values.Where(node => node.Project != "dirs.proj")
                     .GroupBy(VersionDirectory))
        {
            token.ThrowIfCancellationRequested();
            string[] consumers = group.Select(node => node.Project)
                .Distinct(StringComparer.Ordinal).ToArray();
            NbgvInputs version = new NbgvInputReader(Checkout.Root).Read(Checkout.Revision,
                group.Key, token);
            if (version.Commit != Checkout.Revision.Commit || version.Directory != group.Key)
                throw Unavailable("NBGV", "Different native version subject.");
            versions.Add(new(version, consumers,
                [.. version.Paths.Select(path =>
                    RequireFile(Path.Combine(Checkout.Root, path), "NBGV")),
                 .. version.ConfigurationCandidates.Select(path => BindCandidate(path, "NBGV"))]));
        }
        return new(Checkout.Revision, graph, [.. nodes.Values], [.. inputs], [.. versions]);

        void Resolve(DotNetNodeIdentity identity)
        {
            if (!nodes.ContainsKey(Key(identity)))
                throw Unavailable("Relation", "Dangling/substituted complete native identity.",
                    identity);
        }

        string VersionDirectory(DotNetBoundNode node)
        {
            string native = node.Native.VersionBaseDirectory;
            if (native.Length == 0) return Parent(node.Project);
            string absolute = Absolute(native);
            if (PhysicalPaths.Equals(absolute, Checkout.Root)) return ".";
            if (!IsInside(absolute))
                throw Unavailable("NBGV", "Version base is outside the endpoint.",
                    node.Native.Identity);
            string directory = Relative(absolute);
            string[] committed = Checkout.Revision.Entries.Where(entry =>
                    entry.Path.StartsWith(directory + "/", OperatingSystem.IsWindows()
                        ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal))
                .Select(entry => entry.Path[..directory.Length])
                .Distinct(StringComparer.Ordinal).ToArray();
            if (committed.Length != 1)
                throw Unavailable("NBGV", "Version base has no unique committed directory.",
                    node.Native.Identity);
            return committed[0];
        }
    }

    internal static HashSet<(string Project, string Globals)> ReachableControl(string root,
        IEnumerable<DotNetGraphNode> nodes, DotNetGraphEdge[] edges, bool required)
    {
        var comparer = new NativeIdentityComparer();
        var closure = new HashSet<(string Project, string Globals)>(comparer);
        string application = Path.GetFullPath(DotNetTaskHost.ControlProject, root);
        DotNetGraphNode[] control = nodes.Where(node => !node.OuterBuild &&
            PhysicalPaths.Equals(node.Identity.Project, application)).ToArray();
        if (control.Length == 0 && !required) return closure;
        if (control.Length != 1)
            throw new InvalidDataException("The control requires one complete native dimension.");
        var references = edges.ToLookup(edge => Key(edge.Consumer), edge => Key(edge.Dependency),
            comparer);
        var cli = Key(control[0].Identity);
        closure.Add(cli);
        var pending = new Queue<(string Project, string Globals)>();
        pending.Enqueue(cli);
        while (pending.TryDequeue(out var project))
            foreach (var dependency in references[project])
            {
                string path = Path.GetRelativePath(root, dependency.Project).Replace('\\', '/');
                if (!DotNetTaskHost.IsControlProject(path))
                    throw new InvalidDataException(
                        "Control project dependencies require a concrete adapter.");
                if (closure.Add(dependency)) pending.Enqueue(dependency);
            }
        return closure;
    }

    internal static (string Project, string Globals) Key(DotNetNodeIdentity identity)
    {
        if (identity is null || identity.Globals is null ||
            identity.Globals.Any(pair =>
                string.IsNullOrWhiteSpace(pair.Key) || pair.Value is null) ||
            identity.Globals.Keys.Distinct(StringComparer.OrdinalIgnoreCase).Count() !=
                identity.Globals.Count)
            throw new InvalidDataException("Malformed complete native identity.");
        var properties = new Dictionary<string, string>(identity.Globals,
            StringComparer.OrdinalIgnoreCase);
        if (properties.GetValueOrDefault("Configuration") is not ("Debug" or "Release") ||
            properties.GetValueOrDefault("ContinuousIntegrationBuild") != "true" ||
            properties.GetValueOrDefault("RestoreLockedMode") != "true")
            throw new InvalidDataException("Unsupported native operation globals.");
        // MSBuild property names are insensitive to case. Preserve returned values
        // in the graph; only the lookup key uses that native equality contract.
        return (Absolute(identity.Project), JsonSerializer.Serialize(properties
            .Select(pair => new KeyValuePair<string, string>(
                pair.Key.ToUpperInvariant(), pair.Value))
            .OrderBy(pair => pair.Key, StringComparer.Ordinal).ToArray(),
            DotNetNativeJson.Default.KeyValuePairStringStringArray));
    }

    internal sealed class NativeIdentityComparer :
        IEqualityComparer<(string Project, string Globals)>
    {
        public bool Equals((string Project, string Globals) first,
            (string Project, string Globals) second) =>
            PhysicalPaths.Equals(first.Project, second.Project) && first.Globals == second.Globals;
        public int GetHashCode((string Project, string Globals) value) =>
            HashCode.Combine(PhysicalPaths.GetHashCode(value.Project),
                StringComparer.Ordinal.GetHashCode(value.Globals));
    }

    private void ValidateProvider(DotNetGraphInput input)
    {
        DotNetInputProvider? provider = input.Provider;
        bool admitted = provider is not null && Path.IsPathFullyQualified(provider.Root) &&
            !string.IsNullOrWhiteSpace(provider.Identity) && provider.Version is not null &&
            File.Exists(input.Path) && (provider.Kind switch
            {
                "Toolset" or "Sdk" or "LockedPackage" => input.Stage == "Evaluation" &&
                    input.Role is not ("Project" or "CentralPackageConfiguration") &&
                    !IsCandidate(input.Role),
                "TraversalPackage" => input.Stage == "Evaluation" &&
                    input.Role is not ("Project" or "CentralPackageConfiguration") &&
                    !IsCandidate(input.Role) && PhysicalPaths.Equals(input.Consumer.Project,
                        entryPath),
                "RestoreGenerated" => input.Role == "Import" && input.Stage == "Evaluation",
                "RestoreAssets" => input.Role == "RestoreAssets" && input.Stage == "LockedRestore",
                "RestoreEnvironment" => input.Role == "RestoreConfiguration" &&
                    input.Stage == "LockedRestore" && !IsInside(input.Path),
                _ => false,
            });
        if (!admitted)
            throw Unavailable(input.Role, "Necessary source has no supported native provider: "
                + input.Path + ", stage " + input.Stage, input.Consumer);
    }

    internal string BindCandidate(string path, string role)
    {
        string absolute = Path.GetFullPath(Path.Combine(Checkout.Root, path));
        if (coordinates.ContainsKey(absolute)) return RequireFile(absolute, role);
        if (!IsInside(absolute) || File.Exists(absolute) || Directory.Exists(absolute))
            throw Unavailable(role, "Unsupported candidate source: " + path);
        return Relative(absolute);
    }

    internal string RequireFile(string path, string role)
    {
        if (!coordinates.TryGetValue(Absolute(path), out GitEntry? entry) ||
            entry.ObjectType != "blob" || entry.Mode is not ("100644" or "100755"))
            throw Unavailable(role, "Required input is not regular committed source: " + path);
        OwnedPath.RequireRepositoryRelative(entry.Path);
        return entry.Path;
    }

    private bool IsInside(string path) => Path.GetFullPath(path).StartsWith(Checkout.Root +
        Path.DirectorySeparatorChar, OwnedPath.Comparison);

    private string Relative(string absolute)
    {
        string relative = Path.GetRelativePath(Checkout.Root, absolute).Replace('\\', '/');
        OwnedPath.RequireRepositoryRelative(relative);
        return relative;
    }

    private static bool IsCandidate(string role) => role is "GlobalAnalyzerConfigFiles" or
        "PotentialEditorConfigFiles" or "SdkConfigurationCandidate" or
        "ConfigurationCandidate" or "RestoreLockCandidate";

    private static string Absolute(string path) =>
        OwnedPath.Absolute(path, "Native endpoint coordinates must be absolute.");

    internal static string Parent(string path) => path.LastIndexOf('/') is int separator &&
        separator >= 0 ? path[..separator] : ".";

    private InvalidDataException Unavailable(string role, string reason,
        DotNetNodeIdentity? consumer = null) => new($"Native .NET fact unavailable at " +
        $"revision {Checkout.Revision.Commit}, endpoint {Checkout.Root}, " +
        $"consumer {JsonSerializer.Serialize(consumer,
            DotNetNativeJson.Default.DotNetNodeIdentity)}, " +
        $"role {role}: {reason}");
}
