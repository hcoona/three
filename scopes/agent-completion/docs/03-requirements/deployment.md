# Session and stop deployment

Basis: [Agent feedback](../../../../repo/docs/03-requirements/engineering-platform.md#platform-011) and [workspace consumption](../../../../repo/docs/02-architecture/apm-packages.md#source-and-consumer).

## STOP-001

The frozen APM workspace must deploy both session baseline capture and
end-of-turn feedback to its configured clients without displacing
[original-input protection](../../../protect-inputs/docs/03-requirements/deployment.md#hook-001).
Target the matching checkout, not an installed tool on PATH. Deployment
does not establish trust or prove the host ran the command.
