# Local workflow source recheck

The accepted [Delivery Wave](https://github.com/hcoona/three/pull/2294) selected
the local integration and the two projects' new architecture models. On
December 5, 2026, the review applied the [Entra recheck registry](rechecks.yaml)
to those decisions. The Bridge's independent provider list and per-OS packaging
belong to the Bridge. The Entra architecture defines account selection,
interaction permission and forced interaction on the existing Windows path.

| Entry       | Applicability and effect                                                                                                                                                                                                      |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RECHECK-001 | The interaction policy applies. The Windows AzureAuth command examined below supplies no documented silent-only broker contract for reuse. Keep explicit interaction permission in V2.                                        |
| RECHECK-002 | The account contract applies. AzureAuth's preferred domain permits an OS-account fallback. V2 retains exact account selection and validates the returned identity.                                                            |
| RECHECK-003 | The Wave includes WSL 2. The Windows interop path and the distinct Linux broker prerequisites are described below.                                                                                                            |
| RECHECK-004 | The Wave and models select no system-browser or redirect-callback mechanism.                                                                                                                                                  |
| RECHECK-005 | The WSL workstream triggers the Linux broker source review. The existing Windows path continues to own its broker context.                                                                                                    |
| RECHECK-006 | Storage stays with the provider. This change selects no reusable Entra store or cache fallback.                                                                                                                               |
| RECHECK-007 | The Bridge refers to an operator-selected profile. The change selects or distributes no Entra Client Profile and preserves its external ownership gate.                                                                       |
| RECHECK-008 | The change selects no Entra publishing mode and leaves the existing Native AOT decision in force.                                                                                                                             |
| RECHECK-009 | The model receives already classified provider failures. The Windows adapter's mapping of service errors, including numeric denial evidence, remains outside this change.                                                     |
| RECHECK-010 | The forced-interaction policy applies. The currently pinned broker takes the unbound sign-in route described below. The model records entry into interaction. Actual UI and credential renewal require separate observations. |

This review accompanies an architecture PR. Release-triggered rechecks apply at
release review.

## Silent-only Windows broker acquisition and account selection

On December 5, AzureAuth issues #464 and #465 were open with zero comments.
Their last updates were respectively `2026-08-17T21:12:04Z` and
`2026-08-27T22:02:13Z`. Both request new guarantees. The inspected upstream
`main` was `00eead2e08afa3df445542ece098fcc7af4373df`.
[Silent-only request](https://github.com/AzureAD/microsoft-authentication-cli/issues/464) · [Strict account request](https://github.com/AzureAD/microsoft-authentication-cli/issues/465)

On Windows the noninteractive environment filter selects Integrated Windows
Authentication. The ordinary broker flow tries its cached account and can enter
interactive acquisition on a miss. The command describes the domain as a
preference. The broker falls back to the operating-system account when lookup
finds no unique cached account. These paths supply neither of the guarantees
that would change the V2 design or justify reusing this provider.
[Mode filter](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/AzureAuth/AuthModeExtensions.cs#L22-L40) · [Command's domain option](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/AzureAuth/Commands/CommandAad.cs#L73-L76) · [Broker acquisition and account selection](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/MSALWrapper/AuthFlow/Broker.cs#L79-L143)

## Forced interaction through the pinned Windows broker

Microsoft's WAM API documents `no_select` and `select_account` prompt values
and a separate `LoginHint`. The page reports update `2026-06-15T17:40:00Z`
and source revision `a4be4ac419c4e857b1c4de7dee22c9f7e0c750f9`.
[WAM API reference](https://learn.microsoft.com/en-us/entra/identity-platform/reference-entra-id-wam-api)

The Windows package lock examined in this recheck resolved MSAL and Broker 4.92.0 and NativeInterop
0.20.7. The restored MSAL and Broker package manifests identify source commit
`2465fc31fa2b481b68660670e2becfd3fba7c631`. The local forced-interaction
builder supplies neither an account nor a login hint. The MSAL builder can
store a requested `Prompt`. Its Windows broker ignores that builder field,
constructs the common native parameters and passes a login hint to the native
sign-in call only when supplied. It copies explicit extra query parameters.
The local adapter supplies no prompt parameter through either route.
[Windows dependency lock](https://github.com/hcoona/three/blob/e2eb4e65725a84a2a28fcff226a932c5c38ce3b7/src/public/app/unofficial-microsoft-entra-authentication-cli/Authentication.Windows/packages.lock.json) · [Local interactive builder](https://github.com/hcoona/three/blob/e2eb4e65725a84a2a28fcff226a932c5c38ce3b7/src/public/app/unofficial-microsoft-entra-authentication-cli/Authentication.Windows/MsalSessionFactory.cs) · [MSAL builder](https://github.com/AzureAD/microsoft-authentication-library-for-dotnet/blob/2465fc31fa2b481b68660670e2becfd3fba7c631/src/client/Microsoft.Identity.Client/ApiConfig/AcquireTokenInteractiveParameterBuilder.cs#L177-L180) · [RuntimeBroker](https://github.com/AzureAD/microsoft-authentication-library-for-dotnet/blob/2465fc31fa2b481b68660670e2becfd3fba7c631/src/client/Microsoft.Identity.Client.Broker/RuntimeBroker.cs#L149-L289) · [Native parameter construction](https://github.com/AzureAD/microsoft-authentication-library-for-dotnet/blob/2465fc31fa2b481b68660670e2becfd3fba7c631/src/client/Microsoft.Identity.Client.Broker/WamAdapters.cs#L130-L211)

The managed-to-native call supports the existing unbound sign-in design.
The broker and Windows determine whether a picker appears and whether an
existing session suffices. This review inspected source and package metadata.
The previously recorded real-host observations retain their own version and
environment limits. [Windows design](../designs/windows-ado-authentication.md#forced-interactive-authentication) · [Historical host observations](experiments/real-host-validation.md#results)

## WSL broker ownership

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
  and can continue through other requested flows. Broker presence gates entry to that flow. Its interaction guarantees require a separate contract.
  [AzureAuth #462](https://github.com/AzureAD/microsoft-authentication-cli/pull/462) · [Flow factory](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/MSALWrapper/AuthFlow/AuthFlowFactory.cs) · [Platform detection](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/MSALWrapper/PlatformUtils.cs) · [Broker construction](https://github.com/AzureAD/microsoft-authentication-cli/blob/00eead2e08afa3df445542ece098fcc7af4373df/src/MSALWrapper/AuthFlow/Broker.cs)

The [existing Windows slice](../designs/windows-ado-authentication.md) owns the
currently selected topology. A WSL caller starts a Windows executable through
interop and Windows owns the broker context. The reviewed sources describe an
additional Linux broker route with different dependencies and state ownership.
The [request-lifetime models](../architecture/models/README.md) cover that
existing Windows slice at the process boundary. New mechanism, profile, cache,
interaction, and release decisions remain subject to their recheck triggers.

## Tenant selectors for existing Windows and WSL callers

On 2026-12-13, [#2443](https://github.com/hcoona/three/issues/2443) prompted a
source review of account validation and existing WSL callers. For RECHECK-002,
003 and 005, upstream [#465](https://github.com/AzureAD/microsoft-authentication-cli/issues/465)
and [#460](https://github.com/AzureAD/microsoft-authentication-cli/issues/460)
remain open. [#462](https://github.com/AzureAD/microsoft-authentication-cli/pull/462)
remains merged. Upstream main still resolves to the revision inspected above
(`00eead2e08afa3df445542ece098fcc7af4373df`). The strict selection and broker
ownership conclusions stand. [MSAL.NET on WSL](https://learn.microsoft.com/en-us/entra/msal/dotnet/acquiring-tokens/desktop-mobile/linux-dotnet-sdk-wsl)
still describes Linux broker and unlocked keyring prerequisites. The Bridge
continues to delegate to the Windows process and stops on failure.

[MSAL audiences](https://learn.microsoft.com/en-us/entra/identity-platform/msal-client-application-configuration)
distinguish organizational access from the broader `common` audience. The effective
audience also depends on the registration. The [tenant reference](https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference)
distinguishes the personal tenant from organizational tenants, including guest
contexts. For RECHECK-007, [Azure DevOps guidance](https://learn.microsoft.com/en-us/azure/devops/integrate/get-started/authentication/entra-oauth)
still warns that generic Entra applications lack native MSA support for this
resource. Keep the existing externally owned Profile gate and the limited
[legacy routing evidence](../architecture/client-application-identity.md#provider-mapping).
No registration or Profile distribution decision changes. Synthetic routing
checks supply no new evidence of live sign-in, consent or service access.
