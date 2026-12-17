# Workflow Delivery Common Integration Tables

These tables own only the Official channel scope and the CLI/boundary payload
table shared by every ecosystem; the MLD owns the other shared inventories and
contracts. The
[MLD](../middle-level-design.md#integration-mapping) states the shared scope and
authority of the integration contracts.

## Official Channel Scope

WD-CHN-002 requires an eligible reviewed official ref. The implemented Workflow
Delivery callers support a narrower set, which this table owns. The retired v1
Official stack ([retired records](../validation/historical-readers.md#retired-records))
is not an Official route.

| Ecosystem       | Official destination | Implemented Official scope                                                                                                                |
| --------------- | -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| Python          | PyPI                 | Smoke unit and `nbgv-python`; live publication only from `refs/heads/main`                                                                |
| Ruby            | RubyGems.org         | Smoke unit and `asciidoctor-latexmath`; live publication only from `refs/heads/main`                                                      |
| npm             | npmjs                | `hexo-renderer-asciidoc` only; live only from `refs/heads/main`                                                                           |
| NuGet           | nuget.org            | Only [NuGet libraries](dotnet.md#concrete-nuget-release-integration). Live from `refs/heads/main`.                                        |
| GitHub Releases | GitHub release       | `image-occlusion-editor`, `cf-ddns-updater`, `coding-agent-notifier`, and `entra-auth-unofficial` 1.0.0; live only from `refs/heads/main` |
| Debian packages | R2 APT               | [`cf-ddns-updater` only](r2-apt-plan.md#release-journey); live publication only from `refs/heads/main`                                    |
| Browser         | Chrome Web Store     | `steam-account-history-to-csv` only; live only from `refs/heads/main`; Buddy is dry run only                                              |
| Browser         | Firefox AMO          | `steam-account-history-to-csv` only; live only from `refs/heads/main`; Buddy is dry run only                                              |
| Browser         | Edge Add-ons         | `steam-account-history-to-csv` only; live only from `refs/heads/main`; Buddy is dry run only                                              |

`ReleasePolicy.RequireEligible` is the one application ref check. Python, Ruby,
GitHub Releases and the [browser stores](browser-store.md#caller-and-channel)
apply it during preparation and again in the privileged publisher; live Buddy
there requires a branch ref under `refs/heads/`. npm applies it in the request
job, during preparation and in each publisher. NuGet applies it during
preparation, in the publisher and whenever a job receives a preparation, with
the same rule. Dry run needs no live ref eligibility. Native Environment branch
policies may constrain a channel further; they do not replace this check.
[`ReleaseUnitCatalog`](../../Ecosystems/ReleaseUnitCatalog.cs) discovers every
committed `workflow-delivery.release-unit.yml` declaration and enforces its
declared `channels` before preparation: Ruby and Python Official accept their
declared units, npm Official accepts only `hexo-renderer-asciidoc` live (leaving
`hcoona-release-smoke-npm` as `official-dry-run` only), NuGet Official accepts
only the library units [registered for the product
recipe](dotnet.md#concrete-nuget-release-integration) (rejecting Buddy-only
`hcoona-release-smoke-github-packages`), GitHub Releases admits
`dev-credential-bridge` for Buddy only, with live Bridge bundle requests
restricted to `refs/heads/main`. It admits the Official units in the table; the
Entra CLI first release has an [exact-archive approval handoff](github-release.md#entra-cli-first-release-handoff).
Browser stores accept Buddy only as `buddy-dry-run`. Adding another Official ref
or Ruby, Python, npm, NuGet or GitHub Releases Official unit, another NuGet
Official destination, or another browser-extension product or store updates the
unit's `workflow-delivery.release-unit.yml` declaration, this table and its
tests together without hardcoded C# or workflow dropdown lists.

## Locked Tool Selection

Root `mise.toml` and `mise.lock` are the only tool and runtime version authority
for Release preparation. Python, npm and Ruby preparation query
`mise ls --json --current --locked <tool>` in the checkout and accept its single
answer only when the version is an exact release, the tool is active in the
prepared tool data and the source is the checkout's root `mise.toml`. The
actual tool must then report that version. The application keeps no version
literal, major line or floor; there is no documented native adapter limit, so a
routine committed update needs no code change. Each failure names the tool and
the failed condition ([`LockedToolSelection`](../../Release/LockedToolSelection.cs)).

The ordinary Release and CI workflows follow the same authority. Each reads
the versions it installs once from the checked-out root `mise.lock` (the .NET
SDK from `global.json`) through
[`locked_tool_versions.py`](../../../../../../eng/scripts/locked_tool_versions.py);
Release jobs without a checkout receive them as the preparing job's outputs and
still install outside the checkout. Root `mise.toml` selects Node exactly, like
UV, PNPM and Ruby, so the Renovate mise manager proposes each patch with its
lock update. The npm publishers use the npm CLI bundled with the locked Node. The npmjs
publisher rejects an npm CLI below 11.5.1 or Node below 22.14.0, the
documented npm trusted-publishing minimums; GitHub Packages has no documented
publisher npm limit.
[`test_python_runtime.py`](../../../../../../tests/eng/test_python_runtime.py)
rejects literal tool versions in every workflow.

## CLI and Boundary Payloads

The application is `WorkflowDelivery.dll`, run with `dotnet`; these are internal
command families with JSON files only at actual process/job boundaries. The
[application interface](../../README.md#commands-and-transfers) and its CLI sources
own exact signatures. Changes to field spelling update producers and consumers
together.
Do not build an envelope registry or independent schema version service.

| Command and caller                                                                                                                                                   | Required inputs                                                                                                                                                    | Output consumed at the next real boundary                                                                                                          |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ci caller-control prepare` in root CI planning                                                                                                                      | Native event name/payload, platform-tested candidate and a fresh owned directory                                                                                   | Comparison basis, candidate, explicit full flag, materialized endpoints and the control resource request                                           |
| `ci caller-dotnet bootstrap` in root CI planning                                                                                                                     | Candidate checkout, built control distribution and fresh transfer directory                                                                                        | Bound candidate `control.json` and transferred control/helper assets                                                                               |
| `ci caller-dotnet prepare` in root CI planning                                                                                                                       | Candidate checkout, fresh state directory and prepared `group-endpoints.json`                                                                                      | Written `.NET` group evaluation request file and its path                                                                                          |
| `ci caller-<node\|python\|ruby> materialize` on the required native runner                                                                                           | Validated `ci-scope`, candidate control transfer and fresh owned directories                                                                                       | Materialized basis/candidate checkouts and caller `context.json` for native planning                                                               |
| `ci caller-dotnet select`, `ci caller-<node\|python\|ruby> plan`, `ci native-preparation-plan`                                                                       | Candidate/comparison identities, changed paths and necessary native facts for the selected command                                                                 | Selected work, its reasons and prerequisites, or the Linux managed preparation scenarios                                                           |
| `ci caller-node runtime` before adopted Node execution                                                                                                               | Candidate checkout, planned Node directory and target runtime key                                                                                                  | Materialized runtime checkout, installed frozen workspace and `NodeRunRequest`                                                                     |
| `ci caller-<dotnet\|node\|python\|ruby> execute` in a selected executor                                                                                              | Selected work, candidate and required native inputs                                                                                                                | `CiOutcome` with per-check statuses, retained command results and output identities where consumed                                                 |
| `ci caller-node retained` in retained matrix jobs                                                                                                                    | Candidate checkout, retained member list, adopted directory and locked PNPM                                                                                        | Retained `pnpm typecheck`/`test`/`build` diagnostics (`0` on pass, `2` on command failure; no `CiOutcome`)                                         |
| `ci caller-dotnet join`, `ci caller-node join` in collection                                                                                                         | Expected work and available candidate-bound results/native job conclusions                                                                                         | Required-check result and missing/failed/unknown reasons; no success from absent work                                                              |
| `release job-inputs <ecosystem> <operation>` in each Release job                                                                                                     | Native run context, request subject, transferred preparation and phase                                                                                             | Request, originals and phase directories; `receive <phase>` binds the received preparation's subject to the request                                |
| `release prepare-<ecosystem>` before write capability                                                                                                                | Source/control revision, unit, channel, destination, live/dry-run mode                                                                                             | Complete qualified original files with native coordinates/version, qualification results, applicable completion checks and maximum intended writes |
| `release observe-*`, `describe-*` without product execution                                                                                                          | Prepared request/files and scoped read access where needed                                                                                                         | Per-file absent/exact/conflict/unknown, native metadata, remaining required checks and proposed missing writes                                     |
| `release publish-*` in the gated publisher                                                                                                                           | Prepared control and originals, reviewed operation identities, native authorization                                                                                | Fresh observation and ordered operations with their actual native outcomes; failure or ambiguity stops subsequent writes                           |
| Final `release observe-*` in the unprivileged verification job; [AMO and Edge](browser-store.md#caller-and-channel) instead use publisher-emitted final observations | Prepared request/files and destination read access where required                                                                                                  | Required [post-publication completion](../design/release.md#post-publication-completion) observations for the complete intended set                |
| `release observe-github-anchor`, `publish-github-anchor` on Official `Python`, `npm`, `Ruby` and `BrowserStore` callers                                              | Prepared request/originals, primary observation/publication and `GITHUB_TOKEN` (`contents: write` only in `publish-github-anchor`)                                 | Anchor tag/release observation and post-destination creation/asset upload at `release/<unit>/v<version>`; no-op when `Anchor` is null              |
| `release complete-*` in collection                                                                                                                                   | Preparation, initial and final observations and publication result (`-` only when omitted), plus anchor initial/final observations and publication when applicable | Satisfied/unsatisfied/unknown with command abnormality, anchor state and unresolved effects kept distinct                                          |

The root CI workflow invokes `eng/scripts/ci_docs_preflight.py select` before
native control preparation. The workflow reads it from the exact basis and
executes it in isolated Python only when the selector and workflow are
unchanged. The preflight receives the platform-tested commit
and event payload, reads the proven classification via read-only Actions
access, and emits the route and exact endpoints. On the documentation route,
it retains a current `ci-scope.json` before the job completes. On a protected
ordinary push, the scope caller exports `documentation_candidates` and the
Python and Ruby callers each export `documentation_paths`. After the normal
required joins pass, `ci_docs_preflight.py emit` intersects those arrays and
binds the result to that run and attempt. The workflow retains this optional
artifact for seven days. See the
[route and result contract](../design/ci.md#documentation-only-execution).

On Official requests with a repository anchor, the read-only
[anchor gate](../../../../../../.github/workflows/workflow-delivery-v3-anchor-gate.yml)
runs `release may-publish-github-anchor` against the primary receipt it
actually receives and the reviewed anchor observation. Only its positive
decision schedules `contents: write`; neither a green publisher job nor a
failed job with missing evidence is sufficient. The separate verifier reads
the evidence available to it; it does not reuse the gate's verdict.

In-process callers use the same typed operations without serializing each row.
The `ci caller-<ecosystem> execute` commands keep stdout as the unchanged
`CiOutcome` JSON. They also write each non-passed check's key, status and
recorded failure text to stderr, the step log. A check without failure text
reports its last unsuccessful native command. Native failure text names the
stage, termination and exit code, followed by the last 4,096 characters of each
of the native error and stderr, trimmed and marked when truncated. Because
MSBuild reports errors on stdout, the .NET graph query also includes a stdout
tail with the same bound. The .NET graph query has no retained artifact, so it
keeps only these bounded stdout and stderr tails; other complete command results
stay in the retained result artifacts. Every message line written to stderr,
including application failure messages, starts with an indented `|` marker,
and check header lines are neutralized the same way.
Each `##[` becomes `#\#[`, so native text cannot start an Actions workflow
command ([`RunnerLog`](../../Platform/RunnerLog.cs)).
The finite [GitHub comparison
mapping](../design/repository-and-selection.md#github-event-comparison) reads native payload
fields directly rather than adding another event declaration. Its implementation
alone does not switch root CI or establish group coverage. Artifact references
crossing jobs carry the same-run immutable artifact ID, and the native download
checks its digest (`digest-mismatch: error`). Qualified file entries carry
relative path, size and digest for package comparison. Each later Release job
binds the received preparation's subject to its request with `release job-inputs
<ecosystem> receive <phase>`. These checks bind actual consumers, not approvals
or a chain of internal facts. A receiving consumer validates the actual
download.

Dry run executes qualification and supported reads, reports hypothetical writes
and missing read authorization, and never enters a write gate.
