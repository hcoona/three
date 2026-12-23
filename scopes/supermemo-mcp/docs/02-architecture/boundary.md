# Scope and sources

[SuperMemo MCP](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/README.md) is the historical project name.
The delivered library imports `psutil`; its Windows module wraps native
calls. The [diagnostic](../../diagnostics/README.md) polls a desktop
independently of the process helper. It can display **other applications'**
menus and window titles. It is not a filter for SuperMemo windows.
There is no server entry point, tool registration, collection editor
or maintained automation service. Neither the [HTML processor](../../../html-sm-processor/README.md)
nor an image editor is part of this executable.

The project authors distinguish operational guidance from investigative
input. Keep the [element, window and menu notes and captured log](https://github.com/hcoona/three/tree/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/knowledge_base),
[attributed discussion](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/scripts/Note1.md) and
[AutoHotkey reference files](https://github.com/hcoona/three/tree/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/references) at their source.
These are neither test fixtures nor new promises. Do not copy captures
into the package, reports or examples. The [original instructions](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/scripts/README.md)
credit [Get Info from Context Menu](https://www.autohotkey.com/boards/viewtopic.php?t=31971).
No claim of full AutoHotkey equivalence follows from the portable checks.

The [prior smoke-test review](https://github.com/hcoona/three/pull/1363)
left the application untested on Linux. An empty desktop would not test
the contract. Compare controlled input and output instead, and retain
the [Windows check](../06-acceptance/diagnostics.md#sm-005).
