namespace AptRepositoryPublisher.Tests;

[TestClass]
public sealed class RepositoryOptionsTests
{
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
}
