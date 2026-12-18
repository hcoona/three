# Enterprise Translation Team Plugin

This Copilot CLI plugin packages role-based custom agents and one shared skill
for enterprise Chinese-English professional document translation workflows.
GitHub Copilot CLI is the only supported target; VS Code integration is
outside this plugin's scope.

The [plugin](src/enterprise-translation-team/plugin.json) is licensed under
CC-BY-NC-SA-4.0. Its [original source](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/lib/enterprise-translation-team)
includes the evaluation fixtures. No public benchmark dataset is bundled.

From the repository root, use the [workspace installation](../../repo/docs/02-architecture/apm-packages.md#install-and-update)
or install the source bundle locally for Copilot development:

```sh
copilot plugin install ./scopes/enterprise-translation-team/src/enterprise-translation-team
```

Reinstall the local plugin after edits. The [package tests](tests/test_package.py)
check all seven agent roles and prepare every evaluation manifest from
both source and frozen APM layouts. No Copilot session is needed:

```sh
mise exec -- uv run --locked pytest scopes/enterprise-translation-team/tests
```

For a single dry run, change to the
[skill directory](src/enterprise-translation-team/skills/enterprise-translation-team/)
and run `mise exec -- python -B scripts/run_copilot_evals.py --mode dry-run`.
See the [evaluation plan](src/enterprise-translation-team/skills/enterprise-translation-team/references/evaluation.md)
for authorized live runs, review gates and the no-plugin baseline.
A successful dry run does not evaluate translation quality or agent behavior.

Terminology is JSON-first and TBX-compatible.
The canonical job termbase is `termbase.job.json`;
`termbase.delta.jsonl` records job-local proposals and conflicts;
`termbase.tbx` is the exchange export;
and `terminology-review.tsv` is a lossy review view only.
