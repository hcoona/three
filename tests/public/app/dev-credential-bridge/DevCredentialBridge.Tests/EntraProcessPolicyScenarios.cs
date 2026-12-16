using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace DevCredentialBridge.Tests;

[TestClass]
public sealed class EntraProcessPolicyScenarios
{
    private static readonly EntraIdentity Identity = new(
        "dev@example.test",
        "11111111-2222-3333-4444-555555555555",
        @"C:\Example Profiles\client.json"
    );

    [TestMethod]
    public async Task MissingProviderReturnsCredentialFreeFailure()
    {
        string missingExecutable = Path.Combine(
            Path.GetTempPath(),
            Guid.NewGuid().ToString("N"),
            "missing-provider"
        );
        EntraResult result = await EntraProcess.AcquireAsync(
            missingExecutable, Identity, allowInteraction: false, CancellationToken.None
        );

        Assert.AreEqual("provider_unavailable", result.Outcome);
        Assert.IsNull(result.AccessToken);
    }

    [TestMethod]
    [DataRow(false, "non-interactive-only", "30")]
    [DataRow(true, "interactive-if-needed", "120")]
    public void ChildInteractionModeFollowsCallerPermission(
        bool allowInteraction, string mode, string timeoutSeconds
    )
    {
        string[] arguments = EntraProcess
            .CreateStartInfo("entra-auth-unofficial.exe", Identity, allowInteraction)
            .ArgumentList.ToArray();

        CollectionAssert.AreEqual(new[]
        {
            "authenticate", "--protocol", "1", "--profile", Identity.ProfilePath,
            "--account-email", Identity.AccountEmail, "--tenant", Identity.TenantSelector,
            "--scope", EntraProtocol.AzureDevOpsScope, "--interaction", mode,
            "--timeout-seconds", timeoutSeconds, "--cancel-on-stdin-close", "--telemetry", "off",
        }, arguments);
    }

    [TestMethod]
    [DataRow(false, "silent", "success")]
    [DataRow(true, "silent", "success")]
    [DataRow(false, "interactive", "invalid_result")]
    [DataRow(true, "interactive", "success")]
    [DataRow(true, "unspecified", "invalid_result")]
    public void ResultInteractionMustBeRecognizedAndPermitted(
        bool allowInteraction, string interaction, string outcome
    )
    {
        EntraResult result = Read(
            Identity, allowInteraction, interaction, Identity.AccountEmail, Identity.TenantSelector,
            Authority + Identity.TenantSelector
        );

        Assert.AreEqual(outcome, result.Outcome);
        Assert.AreEqual(outcome == "success" ? Token : null, result.AccessToken);
    }

    private const string Token = "synthetic-A+B_token";
    private const string Authority = "https://login.microsoftonline.com/";
    private const string Work = "aaaa1111-2222-3333-4444-555555555555";
    private const string Personal = "9188040d-6c67-4c5b-b112-36a304b66dad";

    [TestMethod]
    [DataRow("common", Work, Authority + Work, true)]
    [DataRow("common", Personal, Authority + Personal, true)]
    [DataRow(Personal, Personal, Authority + Personal, true)]
    [DataRow("organizations", Work, Authority + Work, true)]
    [DataRow("organizations", Personal, Authority + Personal, false)]
    [DataRow("organizations", Work, Authority + "organizations", false)]
    [DataRow("common", "common", Authority + "common", false)]
    [DataRow("common", Work, Authority + Personal, false)]
    [DataRow("common", Work, "https://other.test/" + Work, false)]
    [DataRow("common", Work, Authority + Work + "/", false)]
    [DataRow("common", null, Authority + Work, false)]
    [DataRow("common", "00000000-0000-0000-0000-000000000000",
        Authority + "00000000-0000-0000-0000-000000000000", false)]
    [DataRow("common", " " + Work, Authority + " " + Work, false)]
    public void ResultMustNameAnAllowedTenantAndItsCanonicalAuthority(
        string selector, string? tenant, string authority, bool allowed
    )
    {
        var identity = Identity with { TenantSelector = selector };
        EntraResult result = Read(
            identity, false, "silent", Identity.AccountEmail, tenant, authority
        );
        Assert.AreEqual(allowed ? "success" : "invalid_result", result.Outcome);
        Assert.AreEqual(allowed ? Token : null, result.AccessToken);
    }

    [TestMethod]
    [DataRow("common", "someone@example.test", "silent")]
    [DataRow("organizations", null, "silent")]
    [DataRow("common", "dev@example.test", "interactive")]
    public void TenantNeutralCallsRetainTheAccountAndSilentOnlyPolicy(
        string selector, string? account, string interaction
    )
    {
        var identity = Identity with { TenantSelector = selector };
        EntraResult result = Read(identity, false, interaction, account, Work, Authority + Work);
        Assert.AreEqual("invalid_result", result.Outcome);
        Assert.IsNull(result.AccessToken);
    }

    private static EntraResult Read(
        EntraIdentity identity, bool allowInteraction, string interaction, string? accountEmail,
        string? tenantId, string authority
    )
    {
        var now = new DateTimeOffset(2026, 12, 5, 1, 0, 0, TimeSpan.Zero);
        byte[] frame = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            protocol = 1,
            outcome = "success",
            accessToken = Token,
            tokenType = "Bearer",
            expiresOn = now.AddMinutes(10),
            accountEmail,
            tenantId,
            authority,
            scopes = new[] { EntraProtocol.AzureDevOpsScope },
            mechanism = "wam",
            interaction,
            warnings = Array.Empty<string>(),
        }) + "\n");

        return EntraProtocol.ReadResult(0, frame, identity, allowInteraction, now);
    }
}
