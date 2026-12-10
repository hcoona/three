# Hosted Broker deployment verification

This protocol checks the first hosted update path for
[#2351](https://github.com/hcoona/three/issues/2351) and
[#2350](https://github.com/hcoona/three/issues/2350). The
[Delivery Wave](../../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
defines the account, named resources, sessions, effect limits and exclusions.
This document does not authorize an effect. Merge this protocol and the
[initial ledger](hosted-verification-ledger.md) before the first live effect.

The observation is one reviewed GitHub job activating a Broker version through
the Deployer and retaining the revision, version and deployment receipt. The
Broker currently returns HTTP 503 for credential exchange; this run does not
implement or issue R2 credentials, publish APT packages or dispatch a release.
GitHub Environment is the approval authority. An administrator retains a
separate recovery route; normal deployment remains roll-forward.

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
  each bounded effect. A `cf deploy` may upload and change its subdomain, and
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
`prepare-bootstrap.mjs` packages an already-built module into a private
temporary Cloudflare Build Output v1 directory; it does not contact Cloudflare.
It fixes the Broker route and preview settings, the protected GitHub identity,
and a Broker configuration profile. The Deployer's account ID and API token
are declared as secret bindings, not written into that output. Its result is a
local directory and, for the Deployer, the profile fingerprint. Do not commit
the temporary directory or its path.

```sh
mise exec -- node src/private/app/cloudflare-worker-deployer/scripts/prepare-bootstrap.mjs \
  broker src/private/app/cloudflare-worker-deployer/dist/broker-v1.mjs
mise exec -- node src/private/app/cloudflare-worker-deployer/scripts/prepare-bootstrap.mjs \
  deployer src/private/app/cloudflare-worker-deployer/dist/deployer.mjs
```

The second command needs the privately designated `CLOUDFLARE_ACCOUNT_ID` to
calculate its fingerprint. In each output directory, use `cf deploy --prebuilt
--dry-run --no-provision` to validate the output without credentials or API
requests. For the Deployer dry run, add `--secrets-file /dev/stdin` and supply
synthetic secret JSON through standard input. Compare each module with the
corresponding freshly built file. The
local check establishes only that `cf` accepts the artifact and its declared
configuration; it does not establish hosted behavior.

## Bootstrap and verify

1. Confirm the public repository and owner IDs, the protected workflow ref and
   GitHub's OIDC subject match the fixed Deployer bindings. The initial helper
   expects the default subject for `r2-oidc-broker-deploy`; stop if the
   repository or owner has customized that subject. Confirm that the main
   revision and artifact being prepared are the reviewed source.
2. Using the owner's Cloudflare session and a ledger reservation, deploy the
   Broker's prebuilt output. Verify the resulting selected version and record
   its non-secret ID. Confirm its `workers.dev` route and version preview URLs
   are disabled; a URL in provider metadata alone does not establish that it
   is enabled. The owner designates a compatible known-good version separately
   from a successful deployment.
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
4. Temporarily retain the one-time token response only in process memory, with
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
6. Charge one workflow attempt and two Cloudflare mutation attempts, then
   dispatch the dedicated workflow on `main`. The owner reviews the prepared
   revision, artifact digest and profile before approving the job. Retain the
   sanitized run ID, attempt, deployment job ID, revision, candidate digest and
   receipt. Correlate them with GitHub's own [Environment review history](https://docs.github.com/en/rest/actions/workflow-runs#get-the-review-history-for-a-workflow-run),
   accounting for the configured rerun rules. Look up the receipt's deployment
   ID and confirm that it contains exactly the returned version at 100%. A
   successful Free-plan invocation establishes that this call succeeded; it
   does not establish an exact CPU measurement or general performance bound.
   A receipt confirms that call's activation, not completed edge propagation
   or that the same version remains selected forever.
7. Confirm the owner-designated known-good Broker version remains eligible and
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

Broker bootstrap establishes the initial version and selection represented by
`BrokerVersions`; the protected update follows `DeployerSteps` through
admission, upload, activation and confirmation. The administrator's separate
known-good designation and recovery correspond to `BrokerInterface`. The
[refinement tree and model checks](../README.md#refinement-tree) do not prove that Cloudflare,
GitHub, the local helper or the running implementation refine those models.
Retain only sanitized observations and the ledger; distinguish a successful
hosted run from local mocks, the model checks and any unexercised recovery.
