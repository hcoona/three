# Hosted Broker deployment verification

This protocol checks the first hosted deployment and update path for
[#2351](https://github.com/hcoona/three/issues/2351) and
[#2350](https://github.com/hcoona/three/issues/2350). The
[Delivery Wave](../../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
defines the account, named resources, sessions, effect limits and exclusions.
This document does not authorize an effect. Merge this protocol and the
[initial ledger](hosted-verification-ledger.md) before the first live effect.

The observations are two reviewed GitHub jobs: the first activates a Broker
version on a Worker with no selected version, and the second activates a later
version. Retain each revision, version and deployment receipt. The
Broker currently returns HTTP 503 for credential exchange; this run does not
implement or issue R2 credentials, publish APT packages or dispatch a release.
GitHub Environment is the approval authority. An administrator retains a
separate recovery route; normal deployment remains roll-forward.

**Deployment stop:** Do not run a hosted `cf deploy` under this protocol until
an independently reviewed transport control and protocol and ledger updates
requiring its use are accepted on `main`. Every hosted deployment must use that
control. In isolated local tests, `cf` 1.1.0 followed 307/308 responses and
resent a secret-bearing request body. Without an effective control, the
12-attempt deployment reservation cannot be enforced for that behavior.

## Starting state and accounting

- Before any account-level read or write, identify the designated existing R2
  APT account in the private, gitignored root `AGENTS.local.md`. If the file or
  designation is missing, identify it privately with the owner and record the
  designation there before proceeding. Use the owner's interactive `cf` login
  and verify the selected profile and account privately.
  Never put the account ID, private paths, bearer values or raw sensitive
  provider diagnostics in committed evidence or job output.
- For a new interactive session, explicitly request the account, Worker,
  account-token creation and usage-observation scopes needed for this protocol.
  Run `cf auth login` with both `CLOUDFLARE_API_TOKEN` and `CF_API_TOKEN` unset
  and without `--profile`; it authenticates the default profile.
  The CLI's [default login scopes](https://github.com/cloudflare/workers-sdk/blob/8c48b7fdcc699bc7cc6adcfeebb64f6487f9f28b/packages/workers-auth/src/cf/scopes.ts#L530-L536)
  include many unrelated permissions; do not depend on that default for a new
  session.
- Use `cf` 1.1.0 and the repository's locked Node and pnpm toolchain. Run
  administrative provider commands from a clean temporary directory with no
  `.env` or mode-specific environment files, explicitly select `--profile
default`, and unset `CLOUDFLARE_API_TOKEN`, `CF_API_TOKEN`, `CLOUDFLARE_AUTH_PROFILE`,
  `CLOUDFLARE_API_BASE_URL`, `CF_API_BASE_URL`, `CLOUDFLARE_API_HEADERS` and
  `CLOUDFLARE_CI_OVERRIDE_WORKER_NAME`. Leave `DEBUG` and
  `WRANGLER_LOG_SANITIZE` unset so administrative diagnostics do not expose
  secret-bearing request bodies.
  Set the privately verified account ID through `CLOUDFLARE_ACCOUNT_ID`.
  The Worker identity helper below uses the same default OAuth session through
  a pinned `cf` internal client, not an additional credential. It explicitly
  selects the default profile and checks the installed `cf` files, Node and
  Undici versions; it stops if those private interfaces differ. The pinned
  [credential resolution](https://github.com/cloudflare/cf/blob/fc9d819f5bc4abb1f086e50eb39c833dbf7d45b3/packages/cli/src/lib/auth-token.ts#L12-L40)
  and [profile selection](https://github.com/cloudflare/cf/blob/fc9d819f5bc4abb1f086e50eb39c833dbf7d45b3/packages/cli/src/lib/oauth/index.ts#L242-L282)
  are implementation dependencies for this one-time operation, not stable
  public interfaces.
  The CLI's [credential and account selection](https://developers.cloudflare.com/cf/get-started/#credential-order)
  and [prebuilt deploy](https://developers.cloudflare.com/cf/projects/#deploy)
  are provider contracts, not locally proven behavior. Its [worker-name
  override](https://github.com/cloudflare/cf/blob/fc9d819f5bc4abb1f086e50eb39c833dbf7d45b3/packages/cli/src/lib/build-output.ts#L189-L208)
  is independent of the generated Worker name and must remain unset.
- Confirm the account is on Workers Free and has sufficient shared daily
  request headroom for existing workloads and the new Workers. Free includes
  [100,000 account requests per day](https://developers.cloudflare.com/workers/platform/limits/#daily-requests)
  and [10 ms CPU per invocation](https://developers.cloudflare.com/workers/platform/pricing/#workers).
  Record the observation time, current account usage or verified remaining
  requests, and the estimated needs of existing workloads and the new endpoints
  until the next UTC reset. Recheck when the data is stale or new traffic
  changes the estimate; stop if headroom is unknown, insufficient or existing
  workloads are threatened. Do not configure an account-wide spending limit,
  upgrade a plan or create a separately billed product as part of this protocol.
- Before exposing the Deployer, identify the owner-administrator who can
  [disable its `workers.dev` route](https://developers.cloudflare.com/workers/configuration/routing/workers-dev/)
  if traffic threatens existing workloads. Stopping verification alone does
  not prevent further requests to that route. If a stop condition is reached,
  pause verification mutations and hand the situation to the owner for
  independent glass break. An explicit stop ends the grant; otherwise resume
  only after the stop condition is reconciled. Reserve and charge any route
  change made under this Wave in the ledger, including retries. Record any
  independently observed containment separately. Already-submitted work may
  still complete, and a later deployment can enable the route again; verify
  provider state before resuming.
- Read and update the [running ledger](hosted-verification-ledger.md) before
  each bounded effect. Reserve two Cloudflare attempts for the Worker identity
  helper's single create call. Its pinned client disables SDK retries and
  redirects; Node's pinned Fetch can resend a replayable request once on HTTP 421. Local loopback checks cover that case and other failures, not production
  behavior. A `cf deploy` may upload and change its subdomain, and
  may retry; charge the conservative reservation, including failed and
  ambiguous starts. Use only the specified Worker configuration, without
  extra routes, resources or bindings, and pass `--prebuilt --no-provision`.
  The pinned helper's [upload](https://github.com/cloudflare/workers-sdk/blob/8c48b7fdcc699bc7cc6adcfeebb64f6487f9f28b/packages/deploy-helpers/src/deploy/deploy.ts#L683-L715),
  [subdomain update](https://github.com/cloudflare/workers-sdk/blob/8c48b7fdcc699bc7cc6adcfeebb64f6487f9f28b/packages/deploy-helpers/src/triggers/deploy.ts#L1115-L1135)
  and [retry bound](https://github.com/cloudflare/workers-sdk/blob/8c48b7fdcc699bc7cc6adcfeebb64f6487f9f28b/packages/workers-utils/src/retry.ts)
  support the ledger's reservation for direct, non-redirecting endpoints and
  the specified starting state. If that state or bound cannot be established,
  stop before deployment.
- Check whether the two named Workers already exist and whether an existing
  `workers.dev` account subdomain is available. The local procedure assumes
  both Worker names are unused. If an existing Worker or missing account
  subdomain would require different effects, stop for owner disposition rather
  than overwriting unrelated state or registering an account-wide subdomain.

## Prepare locally

Build with the commands in the [Deployer README](../README.md#build-and-local-verification).
`prepare-bootstrap.mjs` packages an already-built Deployer module into a private
temporary Cloudflare Build Output v1 directory; it does not contact Cloudflare.
It fixes the protected GitHub identity and a Broker configuration profile. The
Deployer's account ID and API token
are declared as secret bindings, not written into that output. Its result is a
local directory and, for the Deployer, the profile fingerprint. Do not commit
the temporary directory or its path.

```sh
mise exec -- node src/private/app/cloudflare-worker-deployer/scripts/prepare-bootstrap.mjs \
  deployer src/private/app/cloudflare-worker-deployer/dist/deployer.mjs
```

The command needs the privately designated `CLOUDFLARE_ACCOUNT_ID` to calculate
its fingerprint. In its output directory, use `cf deploy --prebuilt --dry-run
--no-provision --secrets-file /dev/stdin` and supply synthetic secret JSON
through standard input. Compare the module with the freshly built file. The
local check establishes only that `cf` accepts the artifact and its declared
configuration; it does not establish hosted behavior.

## Bootstrap and verify

1. Confirm the public repository and owner IDs, the protected workflow ref and
   GitHub's OIDC subject match the fixed Deployer bindings. The initial helper
   expects the default subject for `r2-oidc-broker-deploy`; stop if the
   repository or owner has customized that subject. Confirm that the main
   revision and artifact being prepared are the reviewed source.
2. Return to the repository root after the dry run. The helper creates its own
   clean temporary directory for provider requests. Before creating either
   Worker, confirm the owner's current `cf` session can
   select the Individual Workers Editor permission group. This does not yet
   establish the Broker resource scope. If the group is not
   selectable, stop; do not substitute an account-wide role or create a token
   to probe the permission. With the verified account ID in
   `CLOUDFLARE_ACCOUNT_ID`, capture the helper's output and diagnostics privately
   and retain only the sanitized outcome. Run
   `mise exec -- node src/private/app/cloudflare-worker-deployer/scripts/provision-broker.mjs --check`.
   This read-only check verifies the account, unused name and permission-group
   selectability. `role-unavailable` is a stop, not evidence that a scoped token
   can be issued.
   After a ledger reservation of two Cloudflare attempts, run the same helper
   with `--create`. It creates the Worker resource without a module, confirms
   that it has never been deployed, and verifies its `workers.dev` and preview
   settings are disabled. If creation or verification is uncertain, stop and
   reconcile before another mutation. Cloudflare's [Worker create API](https://developers.cloudflare.com/api/workers/methods/create/)
   and [separate Worker version and deployment resources](https://developers.cloudflare.com/workers/platform/infrastructure-as-code/)
   describe the provider operations, not a completed hosted observation.
3. Create at most one token scoped to **Individual Workers Editor** for that
   existing Broker only. Cloudflare documents that this role cannot create or
   delete Workers and that [per-Worker access requires an existing Worker](https://developers.cloudflare.com/workers/authorization/workers/#grant-access-to-all-or-selected-workers).
   An independently [observed account-token example](https://cfhelp.guide/learn/workers-assets-release/)
   uses a Worker tag nested under the account resource. Confirm the role ID
   and Broker tag with the provider's current account-token and Worker
   interfaces; do not infer a resource identifier, select all Workers, or use
   an account-wide Workers role. Verify the created token's policy and scope
   using the owner's session. If the exact scope cannot be established, stop.
   If token creation has an ambiguous result or its one-time value is lost,
   stop and reconcile with the administrator; do not create another token.
4. Return to the prepared Deployer output directory created by
   `prepare-bootstrap.mjs` before running `cf deploy --prebuilt`. Temporarily
   retain the one-time token response only in process memory, with
   shell tracing disabled, while verifying its policy. Keep the value out of
   arguments, logs and files. Provide the Deployer's account ID and token as
   JSON through standard input to `cf deploy --prebuilt --no-provision
--secrets-file /dev/stdin`. Precharge the token creation and deploy
   reservations before using a pipeline that can perform both. Clear temporary
   credential copies after use, but retain the owner's login and the
   Deployer-held token. Verify the Deployer's `workers.dev` origin and disabled
   preview URLs. Recheck shared account headroom.
5. Through the existing authorized GitHub session, configure only the named
   `r2-oidc-broker-deploy` Environment and repository fingerprint variable.
   Set `CLOUDFLARE_WORKER_DEPLOYER_URL` in that Environment to the verified
   HTTPS origin, and `CLOUDFLARE_BROKER_PROFILE_SHA256` to the helper's
   fingerprint. Before dispatch, verify the intended reviewers, branch rules,
   administrator bypass policy and rerun approval behavior. The owner reviews
   and releases the Environment job using GitHub's own controls; no separate
   approval attestation is required.
6. Immediately before the first job, recheck that the Broker has no selected
   version; stop if that cannot be established. Charge one workflow attempt
   and two Cloudflare mutation attempts, then dispatch the dedicated workflow
   on `main` for the first Broker version. The owner reviews the prepared
   revision, artifact digest and profile before approving the job. Retain the
   sanitized run ID, attempt, deployment job ID, revision, candidate digest and
   receipt. Correlate them with GitHub's own [Environment review history](https://docs.github.com/en/rest/actions/workflow-runs#get-the-review-history-for-a-workflow-run),
   accounting for the configured rerun rules. Look up the receipt's deployment
   ID and confirm that it contains exactly the returned version at 100%. Check
   the provider's deployment history for evidence of an earlier activation;
   if one exists, the history is incomplete, or the order is uncertain, do not
   claim that this was the first deployment. The pre-dispatch read does not fence other
   operations. A
   successful Free-plan invocation establishes that this call succeeded; it
   does not establish an exact CPU measurement or general performance bound.
   A receipt confirms that call's activation, not completed edge propagation
   or that the same version remains selected forever.
7. Charge another workflow attempt and two Cloudflare mutation attempts, then
   repeat the protected job for a later version. The owner reviews and releases
   this job through GitHub Environment, and its receipt is correlated with its
   own Environment review history and provider deployment record, including the
   exact one-version 100% allocation. Confirm a different version and deployment
   ID and retain its receipt. The candidate may contain the same
   reviewed bytes; in that case this observes a second activation, not a change
   in application behavior. The owner separately designates a compatible
   known-good version; before that decision no restore target is assumed.
8. Confirm the owner-designated known-good Broker version remains eligible and
   that the administrator can prepare the independent deployment command. A
   dry run and eligibility check do not prove an actual restore; use the
   administrator's recovery path only if needed. An older in-flight activation
   may still complete after recovery. Reconcile its outcome without claiming a
   fence or cancelling it.

For an unknown outcome, keep the corresponding charge and reconcile against
the run and provider state before another mutation. If evidence cannot identify
the original call, leave its outcome unknown and hand it to the administrator.
Record who owns the retained Deployer token and live configuration, and the
owner's decision to keep or disable them after acceptance or an explicit stop;
retiring the Wave does not itself revoke the token. An explicit stop ends the
grant; later changes require their own authorization. Do not make unrelated
provider or GitHub changes as cleanup.

## Model and evidence

The provisioned Broker resource has no selected version, matching the initial
`BrokerVersions` state. Each protected deployment follows `DeployerSteps`
through admission, upload, activation and confirmation. The administrator's separate
known-good designation and recovery correspond to `BrokerInterface`. The
[refinement tree and model checks](../README.md#refinement-tree) do not prove that Cloudflare,
GitHub, the local helper or the running implementation refine those models.
Retain only sanitized observations and the ledger; distinguish a successful
hosted run from local mocks, the model checks and any unexercised recovery.
