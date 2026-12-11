# Hosted Broker deployment verification

This protocol checks the first hosted deployment and update path for
[#2351](https://github.com/hcoona/three/issues/2351) and
[#2350](https://github.com/hcoona/three/issues/2350). The
[original Delivery Wave](https://github.com/hcoona/three/blob/ae62ae996a6e602a00b19b489529770ff6cca4b8/docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
defined the account, resources, sessions, effect limits and exclusions for this
completed run. This document does not authorize an effect. New live work
requires its own authorization.

## Result

On 2026-12-11 the owner accepted the hosted verification and chose to retain
the deployed Workers and scoped Deployer token. Two separately approved GitHub
jobs, [first](https://github.com/hcoona/three/actions/runs/48700460887) and
[second](https://github.com/hcoona/three/actions/runs/48701844981), activated
different Worker versions. Both used the same reviewed bytes, so the second
observes another activation, not changed application behavior. The owner
selected the first version as an emergency baseline; version availability and
a recovery command were checked, but recovery was not performed. The
[final ledger](https://github.com/hcoona/three/blob/f4817e453f2fb852791ba59c1746de01d60b92e4/src/private/app/cloudflare-worker-deployer/docs/hosted-verification-ledger.md#hosted-observations-and-reservations)
retains the receipts, limits, observations and owner decisions. This result
does not establish credential exchange or APT integration.

## Protocol

The observations are two reviewed GitHub jobs: the first activates a Broker
version on a Worker with no selected version, and the second activates a later
version. Retain each revision, version and deployment receipt. The
Broker currently returns HTTP 503 for credential exchange; this run does not
implement or issue R2 credentials, publish APT packages or dispatch a release.
GitHub Environment is the approval authority. An administrator retains a
separate recovery route; normal deployment remains roll-forward.

**Deployment stop:** Do not run a hosted `cf deploy` under this protocol until
an independently reviewed transport control and protocol and ledger updates
requiring its use are accepted on `main`. Every hosted `cf deploy` must use that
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
  `CLOUDFLARE_CI_OVERRIDE_WORKER_NAME`. Leave `DEBUG`, `NODE_DEBUG` and
  `WRANGLER_LOG_SANITIZE` unset: diagnostic output can expose request bodies
  or hidden terminal input.
  Set the privately verified account ID through `CLOUDFLARE_ACCOUNT_ID`.
  The Worker identity helper below uses the same default OAuth session through
  a pinned `cf` internal client, not an additional credential. It explicitly
  selects the default profile and checks the installed `cf` files, Node and
  Undici versions; it stops if those private interfaces differ. The pinned
  [credential resolution](https://github.com/cloudflare/cf/blob/fc9d819f5bc4abb1f086e50eb39c833dbf7d45b3/packages/cli/src/lib/auth-token.ts#L12-L40)
  and [profile selection](https://github.com/cloudflare/cf/blob/fc9d819f5bc4abb1f086e50eb39c833dbf7d45b3/packages/cli/src/lib/oauth/index.ts#L242-L282)
  are implementation dependencies for this one-time operation, not stable
  public interfaces.
  Both local helpers reject authentication and endpoint overrides, proxy
  variables and Node startup options listed in `provision-broker.mjs`; unset
  them before starting either helper.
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
2. Return to the repository root after the dry run; the helper creates its own
   clean temporary directory for provider requests. Choose the token-creation
   path authorized by the accepted Delivery Wave.
   With the verified account ID in `CLOUDFLARE_ACCOUNT_ID`, capture the helper's
   output and diagnostics privately and retain only the sanitized outcome.
   For the `cf` token path, run
   `mise exec -- node src/private/app/cloudflare-worker-deployer/scripts/provision-broker.mjs --check`.
   This read-only check verifies the account, unused name and permission-group
   selectability; `role-unavailable` is a stop for that path. It does not yet
   establish the Broker resource scope. For the owner Dashboard token path,
   use `--check-dashboard` instead; `resource-ready` verifies only the account
   and unused name, not that the owner can issue a scoped token. Do not
   substitute an account-wide role or create a token to probe the permission.
   After a ledger reservation of two Cloudflare attempts, run the helper with
   `--create` for the `cf` token path or `--create-dashboard` for the owner
   Dashboard token path. It creates the Worker resource without a module, confirms
   that it has never been deployed, and verifies its `workers.dev` and preview
   settings are disabled. If creation or verification is uncertain, stop and
   reconcile before another mutation. Cloudflare's [Worker create API](https://developers.cloudflare.com/api/workers/methods/create/)
   and [separate Worker version and deployment resources](https://developers.cloudflare.com/workers/platform/infrastructure-as-code/)
   describe the provider operations, not a completed hosted observation.
3. Create at most one token scoped to **Individual Workers Editor** for that
   existing Broker only. On the Dashboard path, the owner selects the existing
   Broker and Editor role in the account-token form, chooses a unique token
   name, and reviews the scope without submitting it. Before submission, use
   the owner `cf` session to enumerate every page of account-token metadata,
   including recently expired tokens, and confirm its visibility is sufficient
   to detect tokens created by this submission. A `list_self`-only view is not
   a complete account listing. If `cf` visibility is insufficient or unknown,
   the owner may instead inspect every page of the same account's Dashboard token
   list before and after submission, checking filters and visibility; use the
   owner `cf` session to read the new token's policy. Retain the private baseline
   only for comparison. Do not close the one-time token display for this check.
   If the role or resource cannot be selected, stop; the empty
   Broker may remain for administrator recovery. Once the form is ready to
   submit, record and push the single permitted pending Dashboard submission in
   the running ledger, then the owner submits once.
   Do not submit the form again, including after a failure or unknown outcome.
   Cloudflare documents that this role cannot create or
   delete Workers and that [per-Worker access requires an existing Worker](https://developers.cloudflare.com/workers/authorization/workers/#grant-access-to-all-or-selected-workers).
   An independently [observed account-token example](https://cfhelp.guide/learn/workers-assets-release/)
   uses a Worker tag nested under the account resource. Confirm the role ID
   and Broker tag with the provider's current account-token and Worker
   interfaces; do not infer a resource identifier, select all Workers, or use
   an account-wide Workers role. Verify the created token's policy and scope
   using the owner's `cf` session. Check every policy and permission group;
   reject extra allow permissions or resources. Confirm the Worker tag and role
   ID from current provider responses, not by guessing. After submission,
   inspect the same complete token list again, compare all new token records
   with the baseline, and stop if the submission's Broker token count is not
   exactly one or cannot be determined. This comparison is an observation, not
   proof that a delayed duplicate cannot appear. Do not disclose the token or
   private IDs in evidence. If the exact scope cannot be established, stop.
   If token creation has an ambiguous result, the submission created
   duplicate Broker tokens or their number is unknown, or the one-time value is
   lost, stop for the administrator. Record and push the observed Dashboard
   outcome, resolving its pending ledger entry before reserving the Deployer
   deployment. An unknown outcome remains pending and blocks that deployment.
4. Temporarily retain the one-time token value only in the Dashboard, clipboard
   or process memory, with shell tracing disabled, while verifying its policy.
   Keep it out of arguments, logs, files and chat. For the Dashboard path, after
   the owner `cf` session has verified the exact policy, temporarily put the
   verified non-secret token ID in the ignored, private root `AGENTS.local.md`
   for the owner to read locally. Charge the 12-attempt Deployer reservation.
   In the Deployer output directory created by `prepare-bootstrap.mjs`, with the designated account ID
   set in `CLOUDFLARE_ACCOUNT_ID`, run the following script from the repository
   using its absolute path (replace `/path/to/three` with the repository root):

    ```sh
    MISE_LOCKFILE=0 mise exec node@26.15.0 -- node /path/to/three/src/private/app/cloudflare-worker-deployer/scripts/deploy-dashboard-token.mjs
    ```

    In that private local terminal, the owner enters the verified token ID and
    pastes the Dashboard token at the hidden prompts. The script uses the token
    as bearer only for read-only [token self-verification](https://developers.cloudflare.com/api/accounts/tokens/methods/verify/).
    This request is not account administration. Only if verification succeeds
    with active status and the ID matches the checked policy does the script
    supply it with the account ID to `cf deploy --prebuilt --no-provision
--secrets-file /dev/stdin`. An identity failure stops before deployment and
    retains the conservative deployment reservation.
    The helper requires a Linux terminal and the system `/bin/sh` and `/bin/cat`.
    The script starts the pinned `cf` binary with a transport guard. The guard
    checks the pinned package, binary, bundled files and the dependency trees
    observed on the bootstrap path (`@cloudflare/build-output-utils`,
    `@cloudflare/config` and `zod`), and rejects dynamically loaded non-built-in
    Node modules outside those verified roots.
    It disables local CLI delegation, allows only the designated Deployer mutation endpoints and
    forces HTTP/1 and stops before a thirteenth mutation dispatch or request
    start, on any redirect, on a mutation
    HTTP response of 400 or greater or mutation transport error, and on an
    unexpected request. It does not inspect application-level error envelopes.
    It suppresses deployment diagnostics and reports only
    command completion; inspect provider state separately. On timeout, SIGINT
    or SIGTERM, the helper signals its local deployment process group to stop.
    An unconfirmed or abruptly terminated run may leave a local process
    running; check it before recovery. A timeout or missing response is unknown and does not prove
    already-submitted provider work was cancelled.
    This procedure does not provide a guarded hosted deployment for the `cf`
    token path; stop before that deployment until its procedure is updated.
    Remove the temporary ID note and clear the clipboard after use;
    retain the owner's login and the Deployer-held token. Verify the Deployer's
    `workers.dev` origin and disabled preview URLs. Recheck shared account headroom.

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
