# Hosted Broker deployment verification ledger

This is the initial, unconsumed ledger for the [hosted verification
protocol](hosted-verification.md). It grants no effects. Start only after the
applicable Delivery Wave, protocol and this initial ledger are accepted on
`main`. The running ledger is the copy on
`operations/broker-hosted-verification-ledger`, not the zero values on `main`.
After those prerequisites are accepted, initialize that branch from `main` only
if it does not already exist. Record its branch link and initial commit in the
description of [protocol PR #2370](https://github.com/hcoona/three/pull/2370);
that description is the fixed location of the initialization marker. Do not
delete, force-push or rewrite the branch. Each session fetches the branch and
reads that initialization marker before spending. Create the branch only when
neither the marker nor the branch exists. If the marker exists but the branch
is missing, or the branch does not contain the recorded initial commit, stop
and reconcile; do not recreate a zero ledger. An inaccessible,
unexpectedly reverted or divergent ledger likewise means the balance is unknown.
After this protocol update is accepted on `main`, apply its accounting rules
to the existing running branch by fast-forward, preserving its initialization
marker, history and all prior charges. Do not create or reset a second ledger.
Carry the old Cloudflare mutation-attempt total into the new outside-Dashboard
submission row. Initialize the Dashboard submission row to zero only after
confirming no such submission has already occurred; otherwise stop and reconcile.

Before each bounded effect, check that the charged total plus the complete
reservation fits the ceiling in every affected category; stop if any balance is
unknown or insufficient. Add a unique `pending` entry, charge its full
reservation, commit and push the sanitized entry by fast-forward. The balance
check must use the remote head that is the parent of that commit. Start the
effect only after the remote acknowledges it. If the push is rejected or its
result is unknown, do not start the effect: fetch and reconcile the ledger,
including whether the reservation landed. Before retrying, repeat the full
balance and pending-entry checks against the current remote head. Record the
observed outcome in a subsequent entry. Failed, partial and ambiguous attempts
count. Reconcile a pending entry before starting another operator mutation; this
does not cancel or fence work already submitted to Cloudflare. A missing
receipt does not show that an operation failed. Record no credentials, private
account identifiers or paths, or raw sensitive diagnostics.

| Bounded effect                                                  | Charged | Ceiling |
| --------------------------------------------------------------- | ------: | ------: |
| Cloudflare mutation attempts outside Dashboard token submission |      18 |      60 |
| Owner Dashboard token submissions                               |       1 |       1 |
| GitHub settings mutation attempts                               |       4 |      20 |
| Protected workflow attempts                                     |       2 |      10 |

The [Delivery Wave](../../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
owns the limits and scope. Stop if its accepted values differ from this table.
Reserve every Cloudflare mutation outside the Dashboard submission that a
command may issue, including automatic retries, before starting it; if that
upper bound is unknown, stop. Before the owner submits the Dashboard token form,
record and push a pending entry charging its single submission. The Dashboard's
background requests and retries are not included in the 60-attempt ceiling, so
no total Cloudflare attempt ceiling is claimed for that path. Record its outcome
and stop for the owner on an unknown or duplicate result; never submit the form
again. For a fresh Worker with only this protocol's bindings and an existing
account subdomain, use the guarded Deployer bootstrap helper and charge 12
Cloudflare attempts. Its pinned `cf` transport guard limits both dispatcher
mutations and mutation request starts to 12, forces HTTP/1, and permits only the
designated Deployer upload or subdomain endpoints. Internal retries count as
request starts; the thirteenth is aborted before sending.
It stops on any redirect, a mutation HTTP response of 400 or greater, a
mutation transport error, an unexpected request or a budget overrun. It does
not inspect application-level error envelopes.
The optional Linux integration test creates an isolated user and network
namespace and exercises the pinned `cf` binary, guard and system pipe with
synthetic inputs. It requires `unshare`, `ip` and user namespaces:

```sh
MISE_LOCKFILE=0 mise exec -- node tests/private/app/cloudflare-worker-deployer/cf-deploy-guard.integration.mjs
```

It does not establish hosted behavior. Never run an unguarded hosted `cf deploy`
under this protocol. Charge
each protected workflow attempt for two Cloudflare attempts whether or not both
requests are observed. A dispatch and each rerun count separately.
For each `provision-broker.mjs --create` or `--create-dashboard` invocation,
charge two Cloudflare attempts. The helper uses one application-level POST with redirects disabled;
the pinned Node 26.15.0 / Undici 8.14.1 [Fetch](https://github.com/nodejs/node/blob/v26.15.0/deps/undici/src/lib/web/fetch/index.js#L1795-L1821)
may repeat a replayable request once after a 421 response. The pinned
[`cf` client](https://github.com/cloudflare/cf/blob/fc9d819f5bc4abb1f086e50eb39c833dbf7d45b3/packages/cli/src/lib/auth.ts#L255-L274)
disables SDK retries. If the
versions, request path or retry bound differ, stop before creating the Worker.
The helper's `--check` and `--check-dashboard` modes are read-only and do not
consume this allowance. Charge `cf` token creation, settings changes, recovery and any other allowed
mutation separately. Do not release a conservative charge merely because a
reply is missing. Record a stop or reconciliation without assuming that an
outstanding request was cancelled.

Use the Workers Free plan and record a sanitized assessment of shared request
headroom before and during the run. If existing workloads are threatened,
headroom is unknown or insufficient, or an action is expected to incur
incremental charges, stop. Do not upgrade the plan or create a separately
billed product. Retain the running ledger with the eventual evidence.

## Hosted observations and reservations

- At 2026-12-11 01:01 UTC, the owner-confirmed Workers Free account had a
  provider-reported 0 requests since the UTC reset. At 00:37 UTC, the
  provider-reported maximum over the preceding seven full days was 309 requests.
  For this run, estimate up to 2,000 existing-workload requests and 1,000
  verification requests until the next reset, with remaining capacity as a
  buffer. These are estimates, not a bound on future traffic; recheck headroom
  before exposing the Deployer or continuing if usage changes. The existing
  workers.dev subdomain was available, and both target names were unused.
- `broker-identity-4bb5459d087e40d7990af9bc9c0a51e4`: **pending**. Reserve two Cloudflare mutation attempts
  for one `provision-broker.mjs --create-dashboard` invocation to create the
  Broker identity without a selected version.
- `broker-identity-4bb5459d087e40d7990af9bc9c0a51e4`: **confirmed** at 2026-12-11 01:03 UTC. The helper observed the newly
  created Broker resource with no selected version and disabled workers.dev
  and preview routes. The two reserved attempts remain charged.
- `dashboard-token-8e2665dd4cfb4643886a5b19d8678fd3`: **pending** at 2026-12-11 02:01 UTC. Charge the one authorized owner
  Dashboard submission for a single Broker-scoped Editor account token. The
  owner reviewed the form; the owner-reported and cf-observed baseline contains
  two existing tokens. No token value or private identifiers are recorded here.
- `dashboard-token-8e2665dd4cfb4643886a5b19d8678fd3`: **confirmed** at 2026-12-11 02:04 UTC. The owner observed one
  new token, and cf verified that it is active and grants only the designated
  Worker Editor role. The existing observed tokens remain visible. This does
  not rule out a delayed duplicate. The submission remains charged.
- At 2026-12-11 02:05 UTC, Cloudflare reported 0 requests since UTC reset;
  the earlier existing-workload and verification estimates remain within the
  owner-confirmed Free allowance. The Broker remained unactivated, the
  Deployer name was unused, the subdomain existed, and the verified token was
  active. Usage estimates are not a bound on later traffic.
- `deployer-bootstrap-d27cd3d8afeb4e999a4280f57439772c`: **pending** at 2026-12-11 02:08 UTC. Reserve 12 Cloudflare mutation
  attempts for one guarded local Deployer bootstrap invocation. The owner
  supplies the verified token through hidden terminal input.
- `deployer-bootstrap-d27cd3d8afeb4e999a4280f57439772c`: **confirmed** at 2026-12-11 02:34 UTC. The owner reported command
  completion. Provider reads showed a single active Deployer version at 100%,
  enabled workers.dev route, disabled previews, and expected binding metadata.
  The retrieved module matched the reviewed local bundle byte-for-byte. The
  Broker remained unactivated. At 02:33 UTC the provider reported one request
  since reset. The 12-attempt conservative reservation remains charged.
- `github-environment-b774fa9bd9f540e59fc66a4d50d5f0fe`: **pending** at 2026-12-11 02:36 UTC. Reserve one GitHub settings attempt
  to create the named Environment with owner review and custom branch policy.
- `github-environment-b774fa9bd9f540e59fc66a4d50d5f0fe`: **confirmed** at 2026-12-11 02:37 UTC. GitHub returned 200 and
  read-back confirmed the named Environment, owner reviewer, allowed self-review,
  custom branch policy mode and administrator bypass enabled, matching the
  existing repository pattern. No branch-name rule or job approval is implied.
- `github-branch-rule-e3fbbde223da4affa8ad4880132318e4`: **pending** at 2026-12-11 02:37 UTC. Reserve one GitHub settings attempt
  to restrict the named Environment to the main branch.
- `github-branch-rule-e3fbbde223da4affa8ad4880132318e4`: **confirmed** at 2026-12-11 02:38 UTC. GitHub returned 200;
  read-back showed exactly one deployment branch rule, matching main.
- `github-environment-variable-9025de444a27493e9c5cb22ee48422e2`: **pending** at 2026-12-11 02:38 UTC. Reserve one GitHub settings attempt
  to configure the verified Deployer origin in the named Environment.
- `github-environment-variable-9025de444a27493e9c5cb22ee48422e2`: **confirmed** at 2026-12-11 02:39 UTC. GitHub returned 201;
  the Environment variable read back equal to the verified Deployer origin.
- `github-profile-variable-5ffff8d4155e4e38b7564d35938089dc`: **pending** at 2026-12-11 02:40 UTC. Reserve one GitHub settings attempt
  to configure the recomputed Broker profile fingerprint repository variable.
- `github-profile-variable-5ffff8d4155e4e38b7564d35938089dc`: **confirmed** at 2026-12-11 02:41 UTC. GitHub returned 201;
  the repository variable read back equal to the recomputed profile fingerprint.
- At 2026-12-11 02:43 UTC, the Broker resource had no selected version and
  its deployment list was empty. A hosted request without authentication was
  rejected with the expected 401. Cloudflare reported two requests since reset.
  GitHub Environment settings use the owner reviewer and main-only branch rule;
  administrator bypass is enabled, and this run will use an explicit owner
  approval. No rerun is assumed or authorized without a new reservation.
- `broker-first-dispatch-665b5793b62b4522b24e9fa83cf3cdfc`: **pending** at 2026-12-11 02:43 UTC. Reserve one protected workflow
  attempt and two Cloudflare mutation attempts for the first Broker deployment.
- `broker-first-dispatch-665b5793b62b4522b24e9fa83cf3cdfc`: **submitted** at 2026-12-11 02:44 UTC. GitHub acknowledged
  [workflow run 48700460887](https://github.com/hcoona/three/actions/runs/48700460887),
  attempt 1 on main at revision `ae62ae996a6e602a00b19b489529770ff6cca4b8`.
  The prepare job is running; the protected deployment remains pending.
- `broker-first-dispatch-665b5793b62b4522b24e9fa83cf3cdfc`: **prepared** at 2026-12-11 02:46 UTC. Attempt 1 prepare job
  completed; deployment job `149698918834` is awaiting the owner. Artifact
  `16482010600` has SHA-256
  `573368043b62c82bd9c9392b24692c8d9421502d6c0947c573c0d2ef192343cf`,
  matching the locally built reviewed Broker module. The artifact profile and
  run revision matched the expected values. Approval and deployment remain
  unconfirmed.
- `broker-first-dispatch-665b5793b62b4522b24e9fa83cf3cdfc`: **confirmed** at 2026-12-11 02:49 UTC. GitHub reports workflow
  run `48700460887`, attempt 1 and deploy job `149698918834` succeeded, with
  owner approval for the named Environment. The receipt names revision
  `ae62ae996a6e602a00b19b489529770ff6cca4b8`, Worker version
  `ebc8cc42-9c3f-4054-a365-5179f45888f3`, and deployment
  `a10b40f7-8fd7-47a2-af83-39ff777f48f6`. Cloudflare read-back matched that
  deployment with exactly that version at 100%; complete returned history
  contained one deployment, and the downloaded module matched the candidate.
  The Broker workers.dev route and previews remained disabled. At 02:49 UTC
  the provider reported three account requests since UTC reset. This records
  the observed call, not a fence or proof of edge propagation.
- At 2026-12-11 02:54 UTC, provider read-back showed the first Broker deployment selected at
  100%, one history entry, both public Broker routes disabled, and three
  account requests since the UTC reset. The current main revision, Environment
  reviewer and main branch rule, Deployer origin and profile fingerprint matched
  the reviewed values. The owner will approve the new Environment job.
- `broker-second-dispatch-0bad718628744e2c8f687fc85aef994f`: **pending** at 2026-12-11 02:54 UTC. Reserve one protected workflow
  attempt and two Cloudflare mutation attempts for the second Broker deployment.
- `broker-second-dispatch-0bad718628744e2c8f687fc85aef994f`: **submitted** at 2026-12-11 02:55 UTC. GitHub acknowledged
  [workflow run 48701844981](https://github.com/hcoona/three/actions/runs/48701844981),
  attempt 1 on main at revision `ae62ae996a6e602a00b19b489529770ff6cca4b8`. The prepare job is running;
  the protected deployment remains pending.
- `broker-second-dispatch-0bad718628744e2c8f687fc85aef994f`: **prepared** at 2026-12-11 02:56 UTC. Attempt 1 prepare job
  completed; deployment job `149703558753` is awaiting the owner. Artifact
  `16481806504` has SHA-256
  `573368043b62c82bd9c9392b24692c8d9421502d6c0947c573c0d2ef192343cf`,
  matching the locally built reviewed Broker module and first candidate. Its
  profile and run revision matched the expected values. Approval and deployment
  remain unconfirmed.
- `broker-second-dispatch-0bad718628744e2c8f687fc85aef994f`: **confirmed** at 2026-12-11 03:02 UTC. GitHub reports workflow
  run `48701844981`, attempt 1 and deploy job `149703558753` succeeded, with
  owner approval for the named Environment. The receipt names revision
  `ae62ae996a6e602a00b19b489529770ff6cca4b8`, Worker version
  `cf2221b1-ddfa-4844-bb78-7d4b51a3047c`, and deployment
  `ced52a11-fffa-45bb-b25c-855b9e94e32e`. Both provider IDs differ from
  the first receipt. Cloudflare read-back matched that deployment with exactly
  that version at 100%; the two-entry deployment history placed it after the
  first deployment. The version was retrievable, and the downloaded module
  matched the reviewed candidate and first version. Broker workers.dev and
  previews remained disabled. At 03:02 UTC the provider reported four account
  requests since UTC reset. This observes a second activation of identical
  bytes, not changed application behavior or completed edge propagation.
- At 2026-12-11 03:12 UTC, the owner separately designated the first Broker version,
  `ebc8cc42-9c3f-4054-a365-5179f45888f3`, as the owner-designated recovery
  baseline. At 03:11 UTC, Cloudflare still listed both versions, including
  that version among the two most recent; the compared compatibility date,
  main module and usage model matched. The later version remained selected at
  100% and Broker public routes remained disabled. After the designation, a
  local `cf workers deployments create --dry-run` for the selected baseline
  exited successfully and showed the intended Worker, version and 100%
  allocation. This check did not execute or establish an actual recovery;
  compatibility of attached resources remains an operational assumption.
  The account-owned Deployer token and live configuration remain under the
  owner's administration.
- At 2026-12-11 03:18 UTC, the owner accepted the hosted deployment evidence and chose
  to retain the deployed Broker, Deployer, scoped account token and live
  configuration for future use. The owner administers the token and live
  configuration. This acceptance covers the deployment path only; Broker
  credential exchange and APT integration remain unimplemented. No further
  Cloudflare or GitHub configuration changes are authorized by this decision.

