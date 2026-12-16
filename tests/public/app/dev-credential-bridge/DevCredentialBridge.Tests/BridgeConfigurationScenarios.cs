using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace DevCredentialBridge.Tests;

[TestClass]
public sealed class BridgeConfigurationScenarios
{
    private const string Packaging = "https://pkgs.dev.azure.com/example/_packaging/";
    private const string StableFeedIndex = "Stable-Feed/nuget/v3/index.json";
    private const string Source = Packaging + StableFeedIndex;
    private const string ProjectSource =
        "https://pkgs.dev.azure.com/example/Build%20Tools/"
        + "_packaging/Stable-Feed/nuget/v3/index.json";
    private const string LegacyPackaging = "https://example.pkgs.visualstudio.com/_packaging/";
    private const string LegacySource = LegacyPackaging + StableFeedIndex;
    private const string Alice = "alice@example.test";
    private const string Bob = "bob@example.test";
    private const string AliceProfile = @"C:\Profiles\Alice Work.json";
    private const string BobProfile = @"C:\Profiles\Bob Work.json";
    private const string AliceTenant = "11111111-2222-3333-4444-555555555555";
    private const string BobTenant = "22222222-3333-4444-5555-666666666666";

    [TestMethod]
    public void FixedTenantRetainsVersionOneGuidNormalization()
    {
        const string padded = "  9188040D-6C67-4C5B-B112-36A304B66DAD  ";
        var config = Config(new Feed(Source, Alice, padded, AliceProfile));
        var selected = config.SelectNuGetBinding(new Uri(Source), Alice);

        Assert.IsNotNull(selected);
        Assert.AreEqual("9188040d-6c67-4c5b-b112-36a304b66dad", selected.TenantSelector);
    }

    [TestMethod]
    public void AliasBindingsStillRequireOneExactTargetAndAccount()
    {
        BridgeConfiguration config = Config(
            new(Source, Alice, "organizations", AliceProfile),
            new(Source, Bob, "common", BobProfile)
        );

        Assert.IsNull(config.SelectNuGetBinding(new Uri(Source), null));
        Assert.IsNull(config.SelectNuGetBinding(new Uri(ProjectSource), Alice));
        Assert.IsNull(config.SelectNuGetBinding(new Uri(Source), "other@example.test"));
        Assert.AreEqual(
            new EntraIdentity(Alice, "organizations", AliceProfile),
            config.SelectNuGetBinding(new Uri(Source), Alice)
        );
        Assert.AreEqual(
            new EntraIdentity(Bob, "common", BobProfile),
            config.SelectNuGetBinding(new Uri(Source), Bob)
        );
        Assert.ThrowsExactly<InvalidDataException>(() => Config(
            new(Source, Bob, "common", BobProfile),
            new(Source, Bob, "organizations", BobProfile)
        ));
    }

    [TestMethod]
    [DataRow("")]
    [DataRow("organization")]
    [DataRow("Organizations")]
    [DataRow("common ")]
    [DataRow("consumers")]
    [DataRow("example.test")]
    [DataRow("https://login.microsoftonline.com/common")]
    [DataRow("00000000-0000-0000-0000-000000000000")]
    public void UnsupportedSelectorsNeverBecomeTenantNeutral(string selector)
    {
        Assert.ThrowsExactly<InvalidDataException>(() =>
            Config(new Feed(Source, Alice, selector, AliceProfile))
        );
    }

    [TestMethod]
    public void SameFeedNameInAnotherProjectUsesItsOwnBinding()
    {
        BridgeConfiguration configuration = Config(
            new(Source, Alice, AliceTenant, AliceProfile),
            new(ProjectSource, Bob, BobTenant, BobProfile)
        );

        Assert.IsEmpty(configuration.Bindings);
        Assert.AreEqual(
            new EntraIdentity(Alice, AliceTenant, AliceProfile),
            configuration.SelectNuGetBinding(new Uri(Source), null));
        Assert.AreEqual(
            new EntraIdentity(Bob, BobTenant, BobProfile),
            configuration.SelectNuGetBinding(new Uri(ProjectSource), null));
    }

    [TestMethod]
    public void ExplicitSelectorResolvesAnOtherwiseAmbiguousExactSource()
    {
        BridgeConfiguration configuration = Config(
            new(Source, Alice, AliceTenant, AliceProfile),
            new(Source, Bob, BobTenant, BobProfile),
            new(ProjectSource, Bob, BobTenant, BobProfile)
        );

        Assert.IsNull(configuration.SelectNuGetBinding(new Uri(Source), null));
        Assert.AreEqual(
            new EntraIdentity(Bob, BobTenant, BobProfile),
            configuration.SelectNuGetBinding(new Uri(Source), "BoB@example.test"));
        Assert.IsNull(configuration.SelectNuGetBinding(new Uri(Source), "unlisted@example.test"));
        Assert.IsNull(configuration.SelectNuGetBinding(new Uri(ProjectSource), Alice));
    }

    [TestMethod]
    [DataRow(Packaging)]
    [DataRow("https://pkgs.dev.azure.com/example/Build%20Tools/_packaging/")]
    [DataRow(LegacyPackaging)]
    [DataRow("https://example.pkgs.visualstudio.com/Build%20Tools/_packaging/")]
    public void FeedViewRequiresItsOwnExactBinding(string prefix)
    {
        const string suffix = "/nuget/v3/index.json";
        string feed = prefix + "Stable-Feed" + suffix;
        string release = prefix + "Stable-Feed@Release" + suffix;
        BridgeConfiguration configuration = Config(
            new(feed, Alice, AliceTenant, AliceProfile),
            new(release, Bob, BobTenant, BobProfile)
        );

        Assert.AreEqual(
            new EntraIdentity(Alice, AliceTenant, AliceProfile),
            configuration.SelectNuGetBinding(new Uri(feed), null));
        Assert.AreEqual(
            new EntraIdentity(Bob, BobTenant, BobProfile),
            configuration.SelectNuGetBinding(new Uri(release), Bob));
        Assert.IsNull(configuration.SelectNuGetBinding(new Uri(release), Alice));
        Assert.IsNull(configuration.SelectNuGetBinding(
            new Uri(prefix + "Stable-Feed@Prerelease" + suffix), null
        ));
        Assert.IsNull(configuration.SelectNuGetBinding(
            new Uri(prefix + "Stable-Feed@release" + suffix), null
        ));

        BridgeConfiguration baseOnly = Config(new Feed(feed, Alice, AliceTenant, AliceProfile));
        Assert.IsNull(baseOnly.SelectNuGetBinding(new Uri(release), null));
        BridgeConfiguration viewOnly = Config(new Feed(release, Bob, BobTenant, BobProfile));
        Assert.IsNull(viewOnly.SelectNuGetBinding(new Uri(feed), null));
    }

    [TestMethod]
    [DataRow(
        ProjectSource,
        "HTTPS://PKGS.DEV.AZURE.COM/example/%42uild%20Tools/_packaging/"
        + StableFeedIndex
    )]
    [DataRow(
        "https://example.pkgs.visualstudio.com/Build%20Tools/_packaging/"
        + StableFeedIndex,
        "HTTPS://EXAMPLE.PKGS.VISUALSTUDIO.COM/%42uild%20Tools/_packaging/"
        + StableFeedIndex
    )]
    public void SafeEscapesAndAuthorityCaseKeepTheExactFeedBinding(
        string source, string escapedSource
    )
    {
        BridgeConfiguration configuration = Config(
            new Feed(source, Alice, AliceTenant, AliceProfile)
        );

        Assert.AreEqual(
            new EntraIdentity(Alice, AliceTenant, AliceProfile),
            configuration.SelectNuGetBinding(new Uri(escapedSource), null));
    }

    [TestMethod]
    public void EscapedReservedPunctuationDoesNotAliasItsLiteralSpelling()
    {
        const string literal =
            "https://pkgs.dev.azure.com/example/Build%20(Tools)/"
            + "_packaging/Stable-Feed/nuget/v3/index.json";
        const string escaped =
            "https://pkgs.dev.azure.com/example/Build%20%28Tools%29/"
            + "_packaging/Stable-Feed/nuget/v3/index.json";
        BridgeConfiguration configuration = Config(
            new(literal, Alice, AliceTenant, AliceProfile),
            new(escaped, Bob, BobTenant, BobProfile)
        );

        Assert.AreEqual(
            new EntraIdentity(Alice, AliceTenant, AliceProfile),
            configuration.SelectNuGetBinding(new Uri(literal), null));
        Assert.AreEqual(
            new EntraIdentity(Bob, BobTenant, BobProfile),
            configuration.SelectNuGetBinding(new Uri(escaped), null));
    }

    [TestMethod]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/Other-Feed/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/stable-feed/nuget/v3/index.json")]
    [DataRow(ProjectSource)]
    [DataRow("/example/_packaging/Stable-Feed/nuget/v3/index.json")]
    public void UnboundSourceNeverFallsBackToOrganizationOrHost(string source)
    {
        BridgeConfiguration configuration = Config(
            new Feed(Source, Alice, AliceTenant, AliceProfile)
        );
        Assert.IsNull(configuration.SelectNuGetBinding(
            new Uri(source, UriKind.RelativeOrAbsolute), Alice
        ));
    }

    [TestMethod]
    [DataRow("http://pkgs.dev.azure.com/example/_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow(
        "https://pkgs.dev.azure.com.evil.test/example/_packaging/"
        + "Stable-Feed/nuget/v3/index.json"
    )]
    [DataRow(
        "https://operator@pkgs.dev.azure.com/example/_packaging/"
        + "Stable-Feed/nuget/v3/index.json"
    )]
    [DataRow("https://pkgs.dev.azure.com:443/example/_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com:444/example/_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow(Source + "?")]
    [DataRow(Source + "#")]
    [DataRow(
        "https://pkgs.dev.azure.com/other/../example/_packaging/"
        + "Stable-Feed/nuget/v3/index.json"
    )]
    [DataRow(
        "https://pkgs.dev.azure.com/example/%2e%2E/_packaging/"
        + "Stable-Feed/nuget/v3/index.json"
    )]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/%2e/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/Stable Feed/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/Stable%2FFeed/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/Stable%5cFeed/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/Stable%252FFeed/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/Stable%3FFeed/nuget/v3/index.json")]
    [DataRow(@"https://pkgs.dev.azure.com/example\_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/Stable-Feed/nuget/v2/index.json")]
    [DataRow("https://pkgs.dev.azure.com/example//_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow(Packaging + "@Release/nuget/v3/index.json")]
    [DataRow(Packaging + "Stable-Feed@/nuget/v3/index.json")]
    [DataRow(Packaging + "Stable-Feed@Release@Other/nuget/v3/index.json")]
    [DataRow(Packaging + "Stable-Feed%40Release/nuget/v3/index.json")]
    [DataRow(Packaging + "Stable-Feed@Release%40x/nuget/v3/index.json")]
    [DataRow(Packaging + "Stable-Feed@Release%2Fother/nuget/v3/index.json")]
    [DataRow(Packaging + "Stable-Feed@Release%ZZ/nuget/v3/index.json")]
    [DataRow(Packaging + "Stable-Feed@%2E%2E/nuget/v3/index.json")]
    [DataRow(
        "https://pkgs.dev.azure.com/example/Build@Tools/"
        + "_packaging/Stable-Feed@Release/nuget/v3/index.json"
    )]
    [DataRow(
        "https://pkgs.dev.azure.com/example@other/"
        + "_packaging/Stable-Feed@Release/nuget/v3/index.json"
    )]
    [DataRow("http://example.pkgs.visualstudio.com/_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow("https://example.pkgs.visualstudio.com.evil.test/_packaging/" + StableFeedIndex)]
    [DataRow("https://example.evil.pkgs.visualstudio.com/_packaging/" + StableFeedIndex)]
    [DataRow(
        "https://example.p\u212Ags.visualstudio.com/_packaging/" + StableFeedIndex,
        DisplayName = "Unicode look-alike in the legacy DNS suffix"
    )]
    [DataRow("https://pkgs.visualstudio.com/_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow("https://example.pkgs.visualstudio.com./_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow("https://-example.pkgs.visualstudio.com/_packaging/Stable-Feed/nuget/v3/index.json")]
    [DataRow("https://operator@example.pkgs.visualstudio.com/_packaging/" + StableFeedIndex)]
    [DataRow("https://example.pkgs.visualstudio.com:443/_packaging/" + StableFeedIndex)]
    [DataRow("https://example.pkgs.visualstudio.com:444/_packaging/" + StableFeedIndex)]
    [DataRow(LegacySource + "?")]
    [DataRow(LegacySource + "#")]
    [DataRow("https://example.pkgs.visualstudio.com/%2e%2e/_packaging/" + StableFeedIndex)]
    [DataRow("https://example.pkgs.visualstudio.com/project/extra/_packaging/" + StableFeedIndex)]
    [DataRow(LegacyPackaging + "Stable%2FFeed/nuget/v3/index.json")]
    [DataRow(LegacyPackaging + "Stable-Feed%40Release/nuget/v3/index.json")]
    public void InvalidServiceIndexIsRejectedInConfigurationAndRequests(string source)
    {
        Assert.ThrowsExactly<InvalidDataException>(() =>
            Config(new Feed(source, Alice, AliceTenant, AliceProfile))
        );

        BridgeConfiguration configuration = Config(
            new Feed(Source, Alice, AliceTenant, AliceProfile)
        );
        Assert.IsNull(configuration.SelectNuGetBinding(new Uri(source), Alice));
    }

    [TestMethod]
    public void DuplicateSourceAndAccountCannotSelectASecondTenantOrProfile()
    {
        Assert.ThrowsExactly<InvalidDataException>(() => Config(
            new(Source, Alice, AliceTenant, AliceProfile),
            new(
                "HTTPS://PKGS.DEV.AZURE.COM/example/_packaging/%53table-Feed/nuget/v3/index.json",
                "ALICE@example.test", BobTenant, BobProfile
            )
        ));
    }

    [TestMethod]
    public void LegacyVersionOneConfigurationNeedsNoNuGetBindings()
    {
        BridgeConfiguration configuration = BridgeConfiguration.Parse("""
            {"version":1,"entraExecutable":"C:\\Tools\\entra-auth-unofficial.exe","bindings":[]}
            """u8.ToArray());

        Assert.IsEmpty(configuration.Bindings);
        Assert.IsNull(configuration.SelectNuGetBinding(new Uri(Source), null));
    }

    private static BridgeConfiguration Config(params Feed[] feeds) =>
        BridgeConfiguration.Parse(JsonSerializer.SerializeToUtf8Bytes(new
        {
            version = 1,
            entraExecutable = @"C:\Tools\entra-auth-unofficial.exe",
            bindings = Array.Empty<object>(),
            nugetBindings = feeds.Select(feed => new
            {
                source = feed.Source,
                accountEmail = feed.Account,
                tenantId = feed.Tenant,
                profile = feed.Profile,
            }),
        }));

    private sealed record Feed(string Source, string Account, string Tenant, string Profile);
}
