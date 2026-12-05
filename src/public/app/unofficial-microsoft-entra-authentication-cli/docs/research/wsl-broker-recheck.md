# WSL broker source recheck

The local-workflow [Delivery Wave change](https://github.com/hcoona/three/pull/2294)
retains x64 WSL 2 as a consumer environment. The December 5, 2026 desk review
evaluated [RECHECK-003 and RECHECK-005](rechecks.yaml) for that decision.

- The official AzureAuth proposal to delegate from WSL to a Windows-side
  AzureAuth helper remains open, last updated `2026-05-13T17:25:51Z`. Its
  expected behavior is proposal text.
  [AzureAuth #460](https://github.com/AzureAD/microsoft-authentication-cli/issues/460)
- Microsoft documents an MSAL.NET application running on Linux in WSL with the
  separately installed Microsoft Identity Broker, an unlocked Linux keyring via
  `libsecret`, and additional Linux dependencies. Its WAM dialog guidance names
  WSL 2.4.13 and later. These are prerequisites for Microsoft's documented path.
  The retrieved page reports update `2026-03-31T12:00:00Z` and source commit
  `5311d7ae10f50276abe58233684d753dbf4d7bf2`.
  [Microsoft's MSAL.NET WSL guidance](https://learn.microsoft.com/en-us/entra/msal/dotnet/acquiring-tokens/desktop-mobile/linux-dotnet-sdk-wsl)
- The official AzureAuth Linux broker change merged at
  `1129bef7e6f613d2a5a57d420a9869a665b61765`. The retrieved upstream `main` at
  `00eead2e08afa3df445542ece098fcc7af4373df` adds the Linux broker only when
  broker mode is requested and the Linux broker executable is present. The
  broker construction selects the MSAL Linux broker and its Linux redirect URI.
  When the broker is unavailable, the factory includes the cached-auth flow
  and can continue through other requested flows. Broker presence is an
  admission check; interaction guarantees require a separate contract.
  [AzureAuth #462](https://github.com/AzureAD/microsoft-authentication-cli/pull/462) · [Flow factory](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/MSALWrapper/AuthFlow/AuthFlowFactory.cs) · [Platform detection](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/MSALWrapper/PlatformUtils.cs) · [Broker construction](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/MSALWrapper/AuthFlow/Broker.cs)

The [existing Windows slice](../designs/windows-ado-authentication.md) owns the
currently selected topology. A WSL caller starts a Windows executable through
interop and Windows owns the broker context. The reviewed sources describe an
additional Linux broker route with different dependencies and state ownership.
The [request-lifetime models](../architecture/models/README.md) cover that
existing Windows slice at the process boundary. New mechanism, profile, cache,
interaction, and release decisions remain subject to their recheck triggers.
