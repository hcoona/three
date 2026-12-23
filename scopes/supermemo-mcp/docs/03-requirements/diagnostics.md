# Private diagnostics

Basis: [Existing SuperMemo project](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/README.md), [monitor features](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/scripts/README.md), [process helper](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/src/supermemo_mcp/__init__.py), [Windows wrapper](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/src/supermemo_mcp/windows_api.py), [polling and display](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/scripts/menu_info_monitor.py) and [package declaration](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/pyproject.toml).

These are inherited operations and observations, not new user approval
of an automation workflow. Where the usage example and implementation
differ, retain the existing program's output conventions. The failure
cases below distinguish reading a value from failing to read one.

## SM-001

A caller looking for SuperMemo 18 or 19 gets the unique matching process
object or no result. More than one match is an error. Ignore unavailable
rows, not other matching processes.

## SM-002

For the local operator, show a usable popup once per observed window
and menu pair. A different pair must refresh the display. On leaving
the menu for a window without a usable popup, show waiting once and
allow the same menu to be shown again. Preserve the [no-window distinction](../04-contracts/menu.md).
An interrupt while polling must stop the monitor.

## SM-003

On display, keep the position, state, text and ID of each item together.
Failure to read a state must not assert positive flags or hide the rest
of the item. This corrects [#2628](https://github.com/hcoona/three/issues/2628).

## SM-004

Keep the private, GPL-3.0-or-later distribution installable with its
declared dependencies and Python floor. A source user must be able to
run the diagnostic against the installed library. Refuse to start the
Windows reader on other platforms. Do not distribute captured material.

## SM-005

On an authorized Windows desktop an operator can inspect a standard
popup under the cursor and stop with Ctrl+C. This requires an actual
interactive check; the scope excludes automatic access to a user session.

## SM-006

When an ordinary item reports a positive text length, read into live
storage before returning its label. Distinguish missing text from a
failed transfer. Preserve the special-item and fallback paths. This
corrects [#2629](https://github.com/hcoona/three/issues/2629).
