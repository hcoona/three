# Finite observations

Use the [pytest suite](../tests/README.md) with the locked TLC. The
[refinement](../docs/05-design/refinement.md) gives the encodings.

| Configuration | Required observation |
| --- | --- |
| [PopupOracle](PopupOracle.cfg) | 800 states, including 400 interrupted histories. Each terminal row contains the polls followed by the corresponding outputs. |
| [WindowOnly](WindowOnly.cfg), [MenuOnly](MenuOnly.cfg) | `ExactDisplay` rejects suppression after only one handle changed. |
| [KeepOld](KeepOld.cfg), [ClearGap](ClearGap.cfg), [Repeat](Repeat.cfg) | `ExactDisplay` rejects stale identity, clearing without a window, or a redundant display. |
| [IgnoreStop](IgnoreStop.cfg) | Stuttering violates `Completion`. |
| [LabelOracle](LabelOracle.cfg) | 21 states, six terminal rows with the size path, native response, result and ordered calls. |
| [DropBuffer](DropBuffer.cfg) | `SizedRead` rejects a lost read. |

A matching count alone cannot substitute for comparing the actual
outputs, including silence and failure.
