# Entra CLI 1.0.0 Release Disposition

This record applies only to the initial `entra-auth-unofficial` 1.0.0 GitHub
Release and first manual WinGet listing under
[Issue #2523](https://github.com/hcoona/three/issues/2523) and its
[Delivery Wave](../../../../../../docs/delivery-wave.md#release-entra-cli-100-on-github-and-winget).
The repository owner's support commitment and the coverage actually measured
by quality assurance are separate. The owner selected the 1.0.0 release with
its existing product scope and unchanged opt-in Visual Studio Profile, accepting
the listed evidence gaps instead of requiring additional broker or Profile
attribution observations before publication. This is not a statement that
unobserved tests passed or that Microsoft endorses the implementation.

## Exact subject

- Selected source and executed protocol revision:
  `8520e1dc9b044d6bf2f620be1a158f2e19d3eba1`, `refs/heads/main`.
- [Official run 49973755321](https://github.com/hcoona/three/actions/runs/49973755321),
  attempt 1; retained preparation artifact `17078674498`.
- Application ZIP `entra-auth-unofficial-1.0.0-win-x64.zip`, size 5683985,
  SHA-256 `74eee620cd24a645e749c8828d47c012d2d7ae41e51cc0627ad2b92dbb2a6db0`.
- Symbols ZIP SHA-256
  `5a7ed61f157eb4bdd4dc8ee4b94dd99aaec0d474f51a06f9830418326155bddc`.
  The preparation includes both ZIPs and both checksum sidecars.
- Bundled `visual-studio-legacy-wam.json` SHA-256
  `b7b26fb3bcedeca62087dc3818e858dd9184ca37dbc9eb0abcbd310a839a2c75`.
- Designated Windows 11 x64 build 26300; native WAM, MSAL and Broker 4.93.0,
  NativeInterop 0.20.8, .NET SDK 11.0.101 and Windows validator runtime 11.0.1.

If the run is canceled, expires, or has different bytes or an attempt other than
1, stop. A different candidate cannot inherit this disposition. These pages
are a separate release decision; they do not amend the saved archive, its
changelog, or the protocol under which the observations already ran.

## What was observed

The [credential-free host checkpoint](https://github.com/hcoona/three/issues/2523#issuecomment-7795437439)
verified the exact ZIP, extracted payload, Profile digest, and `--help` and
`--version` from an unrelated directory with a System32-only PATH. Its startup
manifest SHA-256 was
`54c57e332d7aee6f10849f6a0df68316efe211cb78e8d5826e7919621e9d9bee`.
This was a fresh extraction on the designated existing-state host, not a
clean-machine or clean-account installation. The isolated Windows validator
used a public-package cache produced by locked restore and audit under WSL;
Windows locked restore used that cache without the unavailable duplicate audit.
This is not Windows public-restore evidence.

The owner confirmed existing consent and a selected personal account different
from the corporate OS default. The
[broker checkpoint](https://github.com/hcoona/three/issues/2523#issuecomment-7797007886)
records no prior campaign-wide real starts and these observations:

| Request                          | Result and UI                | CLI / validator exits | CLI / validator elapsed |
| -------------------------------- | ---------------------------- | --------------------- | ----------------------- |
| Selected personal, UI permitted  | Validated success, no prompt | 0 / 0                 | 1694 ms / 157 ms        |
| First fresh silent-only process  | Validated success, no prompt | 0 / 0                 | 1561 ms / 114 ms        |
| Second fresh silent-only process | Validated success, no prompt | 0 / 0                 | 693 ms / 120 ms         |

All three routes were `Silent`. The Windows-local validator confirmed strict
selected-account metadata and well-formed Protocol 1 success. Each reported
`persistence_unconfirmed`, never `persistence_failed`; this demonstrates reuse
of usable existing state and warning behavior, not creation or durable storage
of fresh state. No Azure DevOps resource operation was executed. Caller-owned
processes exited; owned scratch remains for evidence and subsequent authorized
checks. Normal WAM state was not cleared. The sanitized evidence packet
SHA-256 is `e6430c1feaac71bdbe79bd7da15d04d5804cbd102e6bb4d0335117ba0dc1aae0`,
its broker manifest is `b42ee3952916b167b44f4b3d98403af5a449ea4f3a23c0f4946cb0ad8dfed612`,
and its six-row ledger is `6b61fb36037d2788d9afaf05d246e3ecda7140161f4a022cf20d82928f457f66`.
One extraction, one interactive-capable request and two silent requests were
spent; no WinGet cycle ran. Do not reset the ledger.

## Evidence exception and remaining risks

The [primary-journey gate](strategy.md#primary-journey-gate) has exact-subject
evidence for the different-default-account case and fresh-process silent reuse.
The [earlier account-type probe](../research/experiments/windows-msal-account-metadata.md#observed-msa-token-git-discovery-and-silent-reuse)
supports the legacy client's narrow Azure DevOps resource association and Git
discovery without a PAT on its documented setup. It is not a 1.0.0 Git result.
The [prior Windows host results](../research/experiments/real-host-validation.md#results)
support historical WAM presentation and cancellation observations, not the
current candidate's interactive result; some prior interactive branches showed
no window and some provider windows outlived CLI termination. The
[Profile recheck](../decisions/0003-treat-client-registration-as-an-external-dependency.md#client-profile-recheck-for-the-100-proposal)
supports qualifying this path, not Microsoft permission or lifecycle guarantees.

For this exact archive and run only, the owner accepts the following residual
release risks in place of further pre-release runtime evidence. Untested cases
remain unverified, requirements are not relaxed, and none of these exceptions
carry forward to another release.

| Affected prerequisite                                                    | Unobserved coverage and remaining risk                                                                                                                                                                                                                                                                                                                                                              |
| ------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Personal selection and secure-state evidence beyond the observed journey | This run did not enumerate alias or same-email ambiguity cases, provision first-use state, confirm durable persistence, or exercise incompatible-state handling and safe recovery. Existing-state success can differ when provider metadata or state changes.                                                                                                                                       |
| Interactive behavior and real-environment lifecycle                      | No interactive branch, visible provider UI, real cancellation, real broker failure/disappearance, concurrent request or broker-level correlation echo (CORE-01) was observed for this archive. Race, prompt and provider-failure behavior remain uncertain outside the actual cases. Dated threat-model dispositions remain historical and are not changed to `Mitigated`.                          |
| External Profile acceptance evidence                                     | The current bundle and its opt-in use are bound and validated for the observed path. Intended reuse or availability, new consent behavior, audit attribution, and visible branding were not independently observed for this archive. The Microsoft-owned registration can change or become unavailable. No default Profile, new registration, broader channel, or Microsoft endorsement is implied. |

The skip of a separate clean Windows machine and the unsigned first release
remain governed by their existing decisions; startup on the designated host
and SHA-256 verification do not substitute for either clean-machine evidence
or Authenticode. No security policy may be relaxed to obtain a pass.

## Still binding

Native AOT preparation and import checks, the source/version/asset identity,
qualified original bytes, public digest readback, and the same-run protected
Environment remain binding. The owner alone decides whether to approve the
pending upload. A published asset must not be overwritten. Report the measured
coverage and remaining gaps when announcing the release; do not describe the
whole support commitment as independently verified.

The user PATH side effect recorded in
[Issue #2523](https://github.com/hcoona/three/issues/2523#issuecomment-7797274421)
is separate from the QA evidence exception. Before continuing host-dependent
work or approving the release, complete the separately authorized exact-entry
repair and record its sanitized result. Keep the candidate scratch while still
needed for bound WinGet checks, then record its safe cleanup or retention.

WinGet requirements are not waived and are not a GitHub Release prerequisite.
After GitHub publication and public digest readback, validate and perform the
local manifest cycle on the same host, including one admitted installed silent
request; verify exact files and clean removal before the separately authorized
manual submission. Repeat the community-source cycle only after acceptance.
Follow the [qualification protocol](first-release-qualification.md) and its
remaining cumulative budget; do not run the original zero-start caller again.
