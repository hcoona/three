# Installed entry points

Basis: [Inherited nbgv-python contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/nbgv-python/README.md). This is a prior product baseline, not a new user decision.

## NBGV-001

A consumer installing a direct wheel or rebuilding from the source archive without Git must discover the Hatch plugin. The version projected for an admitted public beta must preserve the release phase and number.

## NBGV-002

The installed command must work without Hatchling in its runtime dependencies. Forward the requested version query to the selected executable and preserve its output and failure status.
