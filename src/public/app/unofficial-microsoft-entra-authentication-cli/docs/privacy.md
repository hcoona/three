# Unofficial Microsoft Entra Authentication CLI Privacy Notice

This notice describes the Windows CLI and its bundled opt-in Visual Studio
Profile. The CLI is independent and is not a Microsoft product. Windows, WAM,
Microsoft identity services, and the application registration are separate from
this project.

## Information used for authentication

The caller provides the account email, Client Profile, tenant selection, and
requested scopes. The CLI reads the Profile locally and uses the selected
inputs to resolve an account and request access through MSAL and Windows Web
Account Manager (WAM). Microsoft services receive the information needed for
sign-in and token acquisition. Managed MSAL requests such as authority
discovery carry the CLI product name and version in `User-Agent`; WAM owns
its separate network requests, account state, and session storage. The bundled
Profile is used only when explicitly
selected. It identifies a Microsoft-owned Visual Studio client application;
sign-in, consent and audit systems can attribute the request to that
application. See the [Microsoft Privacy Statement](https://www.microsoft.com/privacy/privacystatement)
for Microsoft's processing and applicable controls.

## Local output, state and diagnostics

The caller receives a Protocol 1 result through stdout. A successful result
contains an access token and associated identity and expiry metadata. Treat the
whole output as confidential, including on abnormal process exit. An invoking
application or shell can independently capture or retain it. Do not paste raw
output, real email addresses, or broker logs into bug reports. Sign-in state
may remain in Windows/WAM after the CLI is removed; package removal does not
sign out the user or clear shared authentication state.

Optional `--telemetry stderr` emits bounded diagnostic events locally for the
caller. The CLI does not send those events to the project or operate a telemetry
service. Normal Microsoft authentication traffic is separate from these local
diagnostics. GitHub and Microsoft operate their own package hosting and
discovery services; downloading or installing a package is subject to the
policies of those services.

For privacy or security concerns, follow the project's
[private reporting route](project.md#security-reporting). Send only the details
needed to describe the issue and do not send authentication material.
