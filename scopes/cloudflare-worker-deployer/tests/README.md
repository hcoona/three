# Local Worker checks

Use a trusted disposable Linux x64 environment without operator profiles,
credentials or private inputs. See [repository setup](../../../README.md#local-checks).
Only dependency preparation needs public registries. Use an offline test
environment with loopback available. No account or deployment command.

## Preparation

Use the [locked Linux profile](../verification/adapter/mise.toml) with
mise 2026.11.14. Set `MISE_DATA_DIR` for **the install only** to a fresh
private absolute directory. Trust the reviewed checkout and this profile,
not a user's configuration. For example, with `WORKER_TOOLS` naming that
new directory, from the repository root:

```sh
MISE_DATA_DIR="$WORKER_TOOLS" MISE_TRUSTED_CONFIG_PATHS="$PWD/scopes/cloudflare-worker-deployer/verification/adapter" mise -C scopes/cloudflare-worker-deployer/verification/adapter install --locked node npm:cf
export WORKER_TEST_INSTALLS="$WORKER_TOOLS/installs"
mise exec -- pnpm install --frozen-lockfile
```

Do not replace the root runtime matrix. Keep the profile's lock and both
[package](../verification/adapter/.mise/locks/npm-cf/1.1.0/package.json)
and [graph](../verification/adapter/.mise/locks/npm-cf/1.1.0/aube-lock.yaml)
together. A compatible cf transitive update can fail the existing content
pins. The [fixture](adapter-runtime.mjs) reads that installation offline
from a private profile copy and presents the selected tree at the ordinary
name only in its own child. Check the Node binary against the Linux archive
in [mise.lock](../verification/adapter/mise.lock) on tool changes.
No installed cf command runs in the regular suite. The pinned client sends only to a synthetic
loopback server; the process tests use doubles and local pipe peers.

## Execution

Run `mise exec -- uv run --locked pytest scopes/cloudflare-worker-deployer/tests`
for model and oracle checks. From the root use the workspace member's
`lint`, `typecheck`, `test`, `build`, then `test:delivery` scripts for
direct checks. Run the [Broker tests](../../r2-oidc-broker/tests/README.md)
and [joint suite](../../worker-federation/tests/README.md) as well.
The [committed workspace check](../../../repo/tests/README.md#nodejs-workspaces)
selects all three parents. Count the four additional exact-runtime
prerequisites separately from the selected Vitest parent.
The tests and helpers opt into JavaScript type checking. Production JS
is a compiler input but not uniformly strict. Biome also checks the joint
JS fixtures. See the [acceptance cases](../docs/06-acceptance/update.md)
and [operator exclusions](../docs/07-operations/limits.md).

## Optional offline transport

[DEP-010](../docs/06-acceptance/update.md#dep-010) is a separate, manually
initiated qualification, not a Vitest case, package script or CI step.
It invokes the actual pinned CLI against synthetic loopback services.
Do not run without separate authorization. Never use an operator
environment, a real account, a provider endpoint or a hosted workflow.

On a disposable, credential-free, offline Linux x64 host with the
[prepared tools](#preparation), trusted PATH, user and network namespaces,
`unshare`, `ip`, `/proc`, `/bin/sh` and `/bin/cat`, the entry from this
component is `node tests/cf-deploy-guard.integration.mjs --rehearse`.
The [rehearsal](cf-deploy-guard.integration.mjs) uses the locked child,
a fresh private home and a new loopback-only namespace. Never invoke
its internal child mode directly or omit isolation. Stop if a prerequisite
is unavailable. Record the revision, tool digests, exit and each expected
observation without bodies, secrets or raw diagnostic logs. This result
cannot authorize a [live operation](../docs/07-operations/limits.md).
