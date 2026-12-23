# Check the observable results

## SM-001

Refines [SM-001](../03-requirements/diagnostics.md#sm-001) via [find_sm_processes](../../src/supermemo_mcp/__init__.py): select by observed name and preserve object identity.
Predicate: for each finite observation table, zero, one or multiple valid names determine absence, the unique row or an ambiguity error. There is no cross-call state.

Include both versions, case variation, an unrelated executable with a
matching path, a false suffix, absent names and inaccessible rows.
An inaccessible row between matches must not hide the ambiguity.

## SM-002

Refines [SM-002](../03-requirements/diagnostics.md#sm-002) via [monitor](../../diagnostics/menu_info_monitor.py): compare each printed pair, waiting event and silent poll with the [bounded histories](../05-design/refinement.md), then observe termination.
TLA+: [Poll](../../specs/PopupWatch.tla) → [ExactDisplay](../../verification/PopupOracle.cfg)

Check all 400 histories including the interrupt. Comparing either handle
alone, dropping a reset, treating a missing window as a reset or showing
a repeat must fail. Check `Completion` and the stuttering control too.

## SM-003

Refines [SM-003](../03-requirements/diagnostics.md#sm-003) via [get_state_description](../../diagnostics/menu_info_monitor.py): the [state reader](../../src/supermemo_mcp/windows_api.py) returns a sentinel, not an all-bits mask.
Predicate: for one list the ordered status and text lines depend only on the corresponding item values, independent of previous menus.

Compare failed and successful reads through the formatter. Include
a genuine all-flags mask, zero, a combination, a separator and an
owner-drawn row. Require distinct output for failure and all flags.

## SM-004

Refines [SM-004](../03-requirements/diagnostics.md#sm-004) via [hatchling](../../pyproject.toml): install the private wheel outside the checkout and use the [source diagnostic](../../diagnostics/menu_info_monitor.py) as a consumer.
Predicate: metadata, payload and platform refusal are fixed by the artifact, interpreter and installed requirements, not by earlier calls.

Compare the direct and source-built wheels, verify the source archive
and exercise a private environment without the checkout on its import
path. Removing the Windows module or introducing notes must fail.

## SM-005

Refines [SM-005](../03-requirements/diagnostics.md#sm-005) via [WindowsAPI](../../src/supermemo_mcp/windows_api.py): follow the [interactive procedure](../../diagnostics/README.md) with permission.
TLA+: [Interrupt](../../specs/PopupWatch.tla) → [Completion](../../verification/PopupOracle.cfg)

Only a person on an authorized disposable desktop can compare known
popup contents and transitions with actual console output. The finite
model specifies the stop condition, not native integration evidence.

## SM-006

Refines [SM-006](../03-requirements/diagnostics.md#sm-006) via [get_menu_item_text](../../src/supermemo_mcp/windows_api.py): compare the size and label requests and the final result at the native interface.
TLA+: [Transfer](../../specs/LabelRead.tla) → [SizedRead](../../verification/LabelOracle.cfg)

Check direct and delayed sizes with Unicode text, blank output and
a failed final read. An array assignment that prevents the read must
fail. Check special entries and fallback with controlled responses.
