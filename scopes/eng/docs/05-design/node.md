# Node command refinement

[NodeStep](../../specs/NodeStep.tla) starts after the caller has selected
the runtime and requested a member operation. The public boundary is
[one command](../04-contracts/node.md), not a whole workspace run.

1. Decoding and observing prerequisites stutter before sealing. Match
   the invocation, project, Git object, selected executable and effective
   tool identities. Use the same first executable on Linux as the
   .NET supervisor, ignoring non-executable files. Verify script and
   discovery inputs. A claimed delivery path must name a regular file
   and the manifest must invoke it directly. A mismatch
   closes without dispatch or a fabricated native outcome.
2. Construct the fixed native argument list. Start at most once.
   A refused launch supplies a gap. Never interpret a case ID as
   an argument. Neither an absent program nor a failed process selects
   an alternative command.
3. Supervise the native process. Exit, stdout and stderr can complete
   in any order. Failed drains count as observations of loss. Require
   a fresh output for type listing or Vitest and identify its bytes at
   closure. A failed process and an unavailable output are independent.
4. Publish one result. The [caller](../../../../repo/docs/05-design/node.md)
   compares the delivery to the original request and consumes the exact
   bytes, even on a completed failure.

Fair completion assumes finite files, terminating children, eventual EOF
and responsive storage. Host cancellation may leave no receipt. The model
does not prove these assumptions or the semantics of build scripts.
