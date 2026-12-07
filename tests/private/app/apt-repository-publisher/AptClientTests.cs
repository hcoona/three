namespace AptRepositoryPublisher.Tests;

[TestClass]
[OSCondition(OperatingSystems.Linux)]
public sealed class AptClientTests
{
    public TestContext TestContext { get; set; } = null!;

    [TestMethod]
    public async Task AptInstallsPinnedVersionThenResolvesDependencyUpgradeAndForeignArchitecture()
    {
        var ct = TestContext.CancellationToken;
        await using var repo = await NativeRepository.CreateAsync(ct);
        var old = await repo.MakeDebAsync(
            "portable-fixture", "1.0-1", "all", "installed version one");
        var latest = await repo.MakeDebAsync(
            "portable-fixture", "2.0-1", "all", "installed version two");
        var dependent = await repo.MakeDebAsync("dependent-fixture", "1.0-1", "all", "dependent",
            depends: "portable-fixture (>= 2.0-1)");
        var foreign = await repo.MakeDebAsync("foreign-fixture", "3.0-1", "arm64", "foreign");
        Assert.AreEqual(0, await repo.PublishAsync(old));

        var source = Path.Combine(repo.Root, "served");
        repo.Export(source);
        // The file acquisition method compares whole-second mtimes on the next update.
        File.SetLastWriteTimeUtc(Path.Combine(source, "dists", "stable", "InRelease"),
            DateTime.UnixEpoch.AddYears(45));
        var conf = Path.Combine(repo.Root, "apt.conf");
        var etc = Path.Combine(repo.Root, "etc");
        var state = Path.Combine(repo.Root, "state");
        var cache = Path.Combine(repo.Root, "cache");
        var log = Path.Combine(repo.Root, "log");
        var install = Path.Combine(repo.Root, "installed");
        var dpkg = Path.Combine(install, "var", "lib", "dpkg");
        foreach (var directory in new[]
        {
            $"{etc}/parts", $"{etc}/sources.list.d", $"{etc}/trusted.gpg.d",
            $"{state}/lists/partial", $"{cache}/archives/partial", log,
            $"{dpkg}/updates", $"{dpkg}/info", $"{install}/var/log",
        })
        {
            Directory.CreateDirectory(directory);
        }

        await File.WriteAllTextAsync($"{dpkg}/status", string.Empty, ct);
        await File.WriteAllTextAsync($"{etc}/sources.list",
            $"deb [signed-by={repo.Keyring} by-hash=force] "
            + $"{new Uri(source).AbsoluteUri} stable main contrib\n", ct);
        await File.WriteAllTextAsync(conf, $$"""
            Dir::Etc "{{etc}}";
            Dir::Etc::Parts "parts";
            Dir::Etc::main "/dev/null";
            Dir::State "{{state}}";
            Dir::State::status "{{dpkg}}/status";
            Dir::Cache "{{cache}}";
            Dir::Log "{{log}}";
            APT::Architecture "amd64";
            APT::Architectures { "amd64"; "arm64"; };
            APT::Sandbox::User "{{Environment.UserName}}";
            APT::Update::Error-Mode "any";
            Acquire::Languages "none";
            DPkg::Use-Pty "false";
            DPkg::Options { "--root={{install}}"; "--force-not-root"; "--log={{log}}/dpkg.log"; };
            """, ct);
        var env = new Dictionary<string, string>(StringComparer.Ordinal) { ["APT_CONFIG"] = conf };
        await NativeRepository.RunAsync("apt-get", ["update"], ct, env);
        Assert.AreEqual(0, await repo.PublishAsync(latest));
        Assert.AreEqual(0, await repo.PublishAsync(dependent, component: "contrib"));
        Assert.AreEqual(0, await repo.PublishAsync(foreign, component: "contrib"));
        repo.Export(source);
        var pinned = await NativeRepository.RunAsync("apt-cache",
            ["policy", "portable-fixture"], ct, env);
        StringAssert.Contains(pinned, "Candidate: 1.0-1");

        await NativeRepository.RunAsync("apt-get",
            ["install", "--assume-yes", "portable-fixture=1.0-1"], ct, env);
        var marker = Path.Combine(install, "usr", "share", "portable-fixture", "marker");
        Assert.AreEqual("installed version one", await File.ReadAllTextAsync(marker, ct));
        await NativeRepository.RunAsync("apt-get", ["update"], ct, env);
        var foreignPolicy = await NativeRepository.RunAsync("apt-cache",
            ["policy", "foreign-fixture:arm64"], ct, env);
        StringAssert.Contains(foreignPolicy, "Candidate: 3.0-1");
        await NativeRepository.RunAsync("apt-get",
            ["install", "--assume-yes", "dependent-fixture"], ct, env);
        Assert.AreEqual("installed version two", await File.ReadAllTextAsync(marker, ct));
        Assert.AreEqual("dependent", await File.ReadAllTextAsync(
            Path.Combine(install, "usr", "share", "dependent-fixture", "marker"), ct));
        var status = await NativeRepository.RunAsync("dpkg-query", [$"--admindir={dpkg}", "--show",
            "--showformat=${Package} ${Version} ${db:Status-Status}\\n",
            "portable-fixture", "dependent-fixture"], ct);
        var installed = status.Split('\n', StringSplitOptions.RemoveEmptyEntries);
        Assert.Contains("portable-fixture 2.0-1 installed", installed);
        Assert.Contains("dependent-fixture 1.0-1 installed", installed);
    }
}
