# Starting eng from this checkout

For [PLATFORM-002](../03-requirements/engineering-platform.md#platform-002),
use a trusted, stable Git worktree with the selected toolchain. Running
the launcher can run the reader project's build logic. This is not a
sandbox for inspecting a stranger's checkout. The task and CI direct
builder use a [controlled build environment](../05-design/bootstrap.md#direct-build-environment).
Arbitrary shell variables are not implicit build options. Run the selected
CLI in the caller's environment.

```sh
mise run --quiet --raw eng -- context scopes/eng/src/Program.cs
mise run --quiet --raw eng -- verify layout
```

Run from the root or use a path relative to the invoking directory.
The task uses the existing [script entry](../../scripts/__main__.py).
Its leading `--` hands the remaining arguments to one fixed executable.
It is not a command name. Even help, unknown words, options and a second
`--` belong to [eng](../../../scopes/eng/docs/04-contracts/command-results.md).
The host must not parse the result or decide whether to accept a check.

| Condition | Observable behavior |
| --- | --- |
| No installation or usable local record | Build the explicit project privately. Neither a valid catalog nor an installed tool is a prerequisite. |
| A matching record exists | Verify its files before use. Do not compile or install. Choose the caller's worktree, not the producer's. |
| The build has inputs outside the supported profile | Use a fresh direct build for this call only. No prior selection can justify reuse. |
| An existing record is damaged, preparation fails or the executable cannot start | Diagnose on stderr and fail. No answer from an earlier tool, retry or installation. |
| The command runs | Forward stdout, stderr and the normal exit code, including nonzero exits with findings. Host messages go only to stderr. Never cache command answers. |

A [known installation](../../../scopes/eng/docs/04-contracts/execution.md#repository-checks)
can still be invoked directly. The task does not infer an installed
build's identity from its path or version. CI selects from the exact
candidate and keeps its [private handoff](../../../scopes/eng/verification/README.md#one-job-build)
separate. Neither the fast Git hooks nor the original-input guard calls
this task. The [lifecycle package](agent-feedback.md) uses it at session
start and turn end in an explicitly trusted checkout. These are not
pre-commit or pre-write checks.

See [selection](../05-design/bootstrap.md),
[diagnosis and recovery](../07-operations/bootstrap.md) and
[acceptance](../06-acceptance/engineering-platform.md#platform-002).
