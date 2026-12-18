# Engineering responsibility acceptance

## PLATFORM-001

Refines [PLATFORM-001](../03-requirements/engineering-platform.md#platform-001) via [check_commands](../../scripts/policy.py): check the registered script vocabulary, not the language or spelling of an implementation file.
Predicate: for one checkout the actual parser choices must be a subset of the retained entry points. Registration order is irrelevant. This bounds the transition, not the contents of each command.

| Change | Required observation |
| --- | --- |
| Add a second owner query behind the existing Python runner | The [public file check](../../tests/test_scripts.py) names the extra command. A different spelling or alias is still a registration. |
| Change only the implementation of an existing query | [Review scope](../../scripts/ci.py) highlights engineering code and the boundary guide. Independent review compares prior decisions and checks for new interpretations. |
| Point an automated decision at an acceptance heading whose only route is manual | Reject the test label. A manual review procedure can coexist with an automated route but is not an automated pass. |
| Put a working test between a component and the repository in an unregistered container | Reject the link even when the runner collects it. The [verified scope comparison](../../../scopes/eng/docs/06-acceptance/scopes.md#eng-005) must not authorize it. |
| Reuse a stale tool after a failed build | No verified scope or successful run. Follow the [build selection cases](../../../scopes/eng/docs/06-acceptance/first-version.md#eng-004); automatic selection is not yet implemented. |

Run the shared file checks and both the repository and `eng` suites.
The first row is the representative check. Follow the remaining links
and inspect the [boundary audit](../../verification/engineering-boundaries.md)
before authorizing a transfer. These cases do not certify the reviewer.
