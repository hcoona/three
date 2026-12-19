# Supervising Node member commands

Basis: [Engineering authority](../../../../repo/docs/02-architecture/adr/0014-engineering-authority.md#decision), [native Node coverage](../../../../repo/docs/03-requirements/ci.md#ci-001) and [job tool selection](first-version.md#eng-004).

## ENG-011

After native discovery a caller can run one selected pnpm member
check in the intended runtime clone. Identify which command completed,
its native exit and the exact machine output available to the job.
Conclusive execution requires the bound checkout, runtime, member,
tool and command inputs. A stale selection, a different checkout of
the same tree, a successful launcher without the required output
or a partial stream cannot establish completion.

A failed command can have a complete receipt. Keep the failure even
if the report is missing too. Never retry a started check or substitute
an installed reader. This [handoff](../04-contracts/node.md) does not
establish that all cases passed or that the project roster is complete.
See [acceptance](../06-acceptance/node.md#eng-011).
