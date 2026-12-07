namespace AptRepositoryPublisher.Tests;

[TestClass]
public sealed class PackageVersionTests
{
    public TestContext TestContext { get; set; } = null!;

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow("1.0", "eq", "0:1.0")]
    [DataRow("0:1.0", "eq", "1.0-0")]
    [DataRow("001:01.0002a003-004b005", "eq", "1:1.2a3-4b5")]
    [DataRow("1.0001234567890123456789012345", "eq", "1.1234567890123456789012345")]
    [DataRow("1.", "eq", "1.0")]
    [DataRow("1.0a", "eq", "1.0a000")]
    [DataRow("1.0-1b", "eq", "1.0-1b000")]
    [DataRow("1.0-a-0", "eq", "1.0-a-00")]
    [DataRow("0:1:02", "eq", "0:1:2")]
    [DataRow("1.0a0b", "lt", "1.0ab")]
    [DataRow("1.0+git1", "lt", "1.0.git1")]
    [DataRow("1.0~rc1", "lt", "1.0")]
    [DataRow("1.0", "lt", "1:1.0")]
    [DataRow("1.0-a-0", "gt", "1.0-a")]
    [DataRow("0:1:02", "lt", "1:2")]
    [DataRow("1:1.0:2", "gt", "1:1.0.2")]
    public async Task PoolKeysAgreeWithDpkgVersionEquality(
        string left, string relation, string right)
    {
        await NativeRepository.RunAsync("dpkg", ["--compare-versions", left, relation, right],
            TestContext.CancellationToken);
        Assert.AreEqual(relation == "eq", string.Equals(PoolKey(left), PoolKey(right),
            StringComparison.Ordinal));
    }

    [TestMethod]
    [DataRow("1.0")]
    [DataRow("1.2.3-1")]
    [DataRow("2.4.0~rc1+git2-3")]
    public void StandardVersionsRetainTheirPoolFilenames(string version)
    {
        Assert.AreEqual($"pool/version-fixture/version-fixture_{version}_amd64.deb",
            PoolKey(version));
    }

    private static string PoolKey(string version)
    {
        var fields = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["Package"] = "version-fixture",
            ["Architecture"] = "amd64",
            ["Version"] = version,
            ["Maintainer"] = "Fixture <fixture@example.invalid>",
            ["Description"] = "package version fixture",
        };
        return new PackageEntry(fields).PoolKey;
    }
}
