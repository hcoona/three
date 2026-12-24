# Federation test project

Use [the Worker prerequisites](../../cloudflare-worker-deployer/tests/README.md#preparation).
From the repository root:

```sh
mise exec -- uv sync --locked --project scopes/worker-federation/tests
mise exec -- uv run --locked --project scopes/worker-federation/tests -m pytest scopes/worker-federation/tests
```

Use the repository's default Node 26 for the observation peer. It runs
with only fixture reads granted and checks that Node denies network access.
This is a guard against mistakes in trusted tests, not a security boundary
against hostile code. The three Node workspace parents are checked separately.

The [isolated lock](uv.lock) keeps Python 3.14.11 and the three upstream
schema prerequisites separate from the root's PyYAML and jsonschema-path
versions. CI selects this project independently, after shared and native
work. Run Pyrefly inside this project. Root Ruff covers the tests.
The [Deployer compiler](../../cloudflare-worker-deployer/tsconfig.json)
includes the native JS fixtures. These are private tests, not another
workspace application.

[Static checks](test_worker_federation.py) use the joint modules and
explicit participant specifications only. Run single-worker TLC with
fingerprint 0 except the complete FederatedWorkers and LocalFederation
searches (four threads, same fingerprint and properties). Keep errors
distinct from exact expected counterexamples.

[HTTP checks](test_worker_http.py) require an already populated pnpm
store. [The fixture](worker_fixture.py) installs the frozen Deployer
dependencies offline without lifecycle scripts in a temporary workspace.
It copies both sources and uses the real compiler for the exchange image,
including a separate changed-expiry control. It does not consume a previous
build or replace the three supervised workspace runs. No network, real
keys, deployment, S3 client or user configuration is needed for the
application calls. See the [observation limits](../docs/05-design/federation.md).
