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

| Bounded effect                    | Charged | Ceiling |
| --------------------------------- | ------: | ------: |
| Cloudflare mutation attempts      |       0 |      60 |
| GitHub settings mutation attempts |       0 |      20 |
| Protected workflow attempts       |       0 |      10 |

The [Delivery Wave](../../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
owns the limits and scope. Stop if its accepted values differ from this table.
Reserve every Cloudflare mutation that a command may issue, including automatic
retries, before starting it; if the upper bound is unknown, stop. For a fresh
Worker with only this protocol's bindings and an existing account subdomain,
`cf` 1.1.0 performs a script upload and subdomain update. Its pinned deployment
helper retries each request at most twice. Charge 12 Cloudflare attempts for
each such `cf deploy`, including retries and a conservative margin. This bound
assumes direct, non-redirecting provider endpoints and no other triggers or
provisioned resources; stop if the starting state or behavior differs. Charge
each protected workflow attempt for two Cloudflare attempts whether or not both
requests are observed. A dispatch and each rerun count separately.
For each `provision-broker.mjs --create` invocation, charge two Cloudflare
attempts. The helper uses one application-level POST with redirects disabled;
the pinned Node 26.15.0 / Undici 8.14.1 [Fetch](https://github.com/nodejs/node/blob/v26.15.0/deps/undici/src/lib/web/fetch/index.js#L1795-L1821)
may repeat a replayable request once after a 421 response. The pinned
[`cf` client](https://github.com/cloudflare/cf/blob/fc9d819f5bc4abb1f086e50eb39c833dbf7d45b3/packages/cli/src/lib/auth.ts#L255-L274)
disables SDK retries. If the
versions, request path or retry bound differ, stop before creating the Worker.
The helper's `--check` mode is read-only and does not consume this allowance.
Charge token creation, settings changes, recovery and any other allowed
mutation separately. Do not release a conservative charge merely because a
reply is missing. Record a stop or reconciliation without assuming that an
outstanding request was cancelled.

Use the Workers Free plan and record a sanitized assessment of shared request
headroom before and during the run. If existing workloads are threatened,
headroom is unknown or insufficient, or an action is expected to incur
incremental charges, stop. Do not upgrade the plan or create a separately
billed product. Retain the running ledger with the eventual evidence.
