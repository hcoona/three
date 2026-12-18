# CircularList requirements

Basis: [Inherited CircularList contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/CircularList/README.md). This is a prior product baseline, not a new user decision.

## RING-001

For a positive capacity and serial additions, iteration must expose the newest bounded suffix in input order. On overflow, a subscriber receives the oldest item once and sees the updated contents. Do not notify while filling the ring.
