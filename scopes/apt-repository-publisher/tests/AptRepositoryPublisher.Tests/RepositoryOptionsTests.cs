namespace AptRepositoryPublisher.Tests;

[TestClass]
public sealed class RepositoryOptionsTests
{
    private const string Account = "0123456789abcdef0123456789abcdef";
    private const string R2Host = Account + ".r2.cloudflarestorage.com";

    [TestMethod]
    [DataRow(null, 3600)]
    [DataRow("1", 1)]
    [DataRow("4294967", 4294967)]
    public void TimeoutAcceptsTheDefaultAndSupportedTimerBoundaries(string? option, int seconds)
    {
        var args = NativeRepository.Arguments(["test.deb"], "public.gpg", new string('A', 40),
            timeoutSeconds: option);
        Assert.AreEqual(TimeSpan.FromSeconds(seconds), RepositoryOptions.Parse(args).Timeout);
    }

    [TestMethod]
    [DataRow("0")]
    [DataRow("-1")]
    [DataRow("1.5")]
    [DataRow("4294968")]
    public void TimeoutRejectsInvalidOrOutOfRangeSeconds(string option)
    {
        var args = NativeRepository.Arguments(["test.deb"], "public.gpg", new string('A', 40),
            timeoutSeconds: option);
        var error = Assert.ThrowsExactly<ArgumentException>(() => RepositoryOptions.Parse(args));
        StringAssert.Contains(error.Message, "timeout");
    }

    [TestMethod]
    [DataRow("https://" + R2Host + "/")]
    [DataRow("https://" + Account + ".eu.r2.cloudflarestorage.com/")]
    [DataRow("https://" + Account + ".fedramp.r2.cloudflarestorage.com/")]
    [DataRow("http://127.0.0.1:9000/")]
    [DataRow("https://localhost:9443/")]
    [DataRow("http://[::1]:9000/")]
    public void EndpointAcceptsR2JurisdictionsAndLoopbackFixtures(string endpoint)
    {
        Assert.AreEqual(endpoint, ParseEndpoint(endpoint).Endpoint.AbsoluteUri);
    }

    [TestMethod]
    [DataRow("http://" + R2Host + "/")]
    [DataRow("https://s3.example.test/")]
    [DataRow("https://" + R2Host + ".example.test/")]
    [DataRow("https://" + Account + ".other.r2.cloudflarestorage.com/")]
    [DataRow("https://invalid-account.r2.cloudflarestorage.com/")]
    [DataRow("https://" + R2Host + ":9443/")]
    [DataRow("https://publisher@" + R2Host + "/")]
    [DataRow("https://" + R2Host + "/bucket")]
    [DataRow("https://" + R2Host + "/?bucket=test")]
    [DataRow("https://" + R2Host + "/#fragment")]
    public void EndpointRejectsUntrustedOriginsAndNonRootAddresses(string endpoint)
    {
        Assert.ThrowsExactly<ArgumentException>(() => ParseEndpoint(endpoint));
    }

    private static RepositoryOptions ParseEndpoint(string endpoint)
    {
        var args = NativeRepository.Arguments(["test.deb"], "public.gpg", new string('A', 40));
        args[Array.IndexOf(args, "--endpoint") + 1] = endpoint;
        return RepositoryOptions.Parse(args);
    }
}
