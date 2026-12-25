# Engineering CLI tests

From the repository root, use the [local tools](../../../README.md#local-checks)
and a fresh directory outside the checkout in place of `../eng-tests`.
The [test project](Eng.Tests/Eng.Tests.csproj) builds the CLI through its
project reference. Run the resulting MSTest executable with the selected SDK.

```sh
mise exec -- dotnet build scopes/eng/tests/Eng.Tests/Eng.Tests.csproj -c Release -p:RestoreLockedMode=true --artifacts-path ../eng-tests
mise exec -- dotnet ../eng-tests/bin/Eng.Tests/release/Eng.Tests.dll --results-directory ../eng-tests/results
mise exec -- uv run --locked pytest scopes/eng/tests
```

| [Acceptance area](../docs/06-acceptance/first-version.md) | Automated evidence |
| --- | --- |
| [ENG-011](../docs/06-acceptance/node.md) | [test_node_execution](test_node_execution.py) contrasts native exits and stream or output loss, using inert [process fixtures](fixtures/Member.py.in) in temporary workspaces. [Delivery](../../../repo/tests/test_node_delivery.py) compares actual receipts with selected steps. |
| [ENG-012](../docs/06-acceptance/dotnet.md) | [Target probes](test_dotnet_execution.py) distinguish two equal selections, payload changes and interrupted execution. [Driver cases](../../../repo/tests/test_dotnet_delivery.py) exercise handoff and result attribution. |
| [ENG-013](../docs/06-acceptance/assessment.md) | [Assessment cases](test_assessment.py) compare the command to the CI model. [Caller controls](../../../repo/tests/test_assessment_handoff.py) change the request or delivery after evaluation. |
| [ENG-010](../docs/06-acceptance/pytest.md) | [WorkerTests](Eng.Tests/WorkerTests.cs) controls exit and drainage. [test_execution](test_execution.py) replays worker histories against actual processes, including an installed tool and a Linux `/dev/full` log failure. |
| [ENG-014](../docs/06-acceptance/pytest.md#eng-014) | [Model enrollment](test_enrollment.py) checks the launch gate, physical assignments and changed eligibility against the oracle. |
| [ENG-017](../docs/06-acceptance/pytest.md#eng-017) | [Both pairs](test_companion.py) exercise the worker protocol. Check each separate exit against the [verdict](test_companion_verdict.py). |
| [ENG-009](../docs/06-acceptance/planning.md) | [ChangeTests](Eng.Tests/ChangeTests.cs) injects bad Git observations. [test_impact](test_impact.py) compares real changes, relationships, installation and full planning. |
| [ENG-008](../docs/06-acceptance/trace.md) | [TraceTests](Eng.Tests/TraceTests.cs) checks the snapshot and producer boundary. [test_trace](test_trace.py) exercises the installed and direct CLI, navigation and rejected traces. |
| [ENG-006](../docs/06-acceptance/scopes.md#eng-006) | [test_scope_tree](test_scope_tree.py) checks the verified view against 32 model observations and compares owner-relative projects with local lookups. |
| [ENG-005](../docs/06-acceptance/scopes.md) | [test_scope_view](test_eng_cli.py) checks opt-in, unavailable and failed observations, direct suites and enclosing scopes. The [workspace consumer](../../../repo/tests/test_acceptance.py) compares actual routes. |
| ENG-001 | [test_guidance_oracle](test_eng_cli.py) compares fresh [TLC observations](../verification/README.md#guidance-oracle) with direct C# CLI output for six queries under four guidance layouts. |
| ENG-001 and ENG-002 | [ProtocolTests](Eng.Tests/ProtocolTests.cs) checks the [command matrix](../verification/CheckProtocol.tla) and [local cases](../verification/CheckLocal.tla). It uses an authored skill beside a deployed manifest. Independent use of an ordinary copy is modeled only. |
| Joint contracts | [Run a 12-case comparison](test_eng_cli.py) and check the [installed reader](test_eng_delivery.py) against [JOINT-001](../../../repo/docs/06-acceptance/joint-contracts.md#joint-001). |
| Ownership and inspection | [BoundaryTests](Eng.Tests/BoundaryTests.cs) covers nested scopes, same-name group and member projects, suites and guidance. [ReaderTests](Eng.Tests/ReaderTests.cs) exercises invalid exports, declarations and configuration. |
| Checkout inventory | [InventoryTests](Eng.Tests/InventoryTests.cs) covers the [inventory matrix](../verification/CheckInventory.tla), distinguishing path resolution failures from unreadable file contents. |
| Repository use | [Checkout checks](../../../repo/verification/catalog/README.md#checking-the-current-repository) exercise the real catalog and context example, partial staging and a fresh clone. |
| ENG-015 | [Completion evidence](test_completion.py) checks published decisions with real Git and synthetic native observations. [Event tests](../../../repo/tests/test_agent_feedback.py) check session state and continuation. |
| Command completion | [CompletionTests](Eng.Tests/CompletionTests.cs) controls the order of stream completion and evaluator exit. [Direct CLI tests](test_eng_cli.py) run Git and Pkl in temporary worktrees, including index changes, links and incomplete scans. |
| ENG-003 and ENG-004 | [Delivery tests](test_eng_delivery.py) compare [two installations](../verification/README.md#execution-probe) and exercise checkout selection. |

The tests select known builds. They do not identify arbitrary MSBuild
inputs or establish CI provenance. The link and permission tests require
POSIX filesystem behavior. Check [Windows junctions](../docs/06-acceptance/first-version.md#path-boundaries)
separately when changing path traversal. See the [model checks](../verification/README.md)
for the assumptions and counterexamples behind these cases.
