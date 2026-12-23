# Windows menu monitor

A source diagnostic for standard popup menus (window class `#32768`).
The implementation uses the installed `supermemo_mcp.windows_api`
module. The [original notes](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/scripts/README.md)
credit [Get Info from Context Menu](https://www.autohotkey.com/boards/viewtopic.php?t=31971).
No AutoHotkey runtime is needed.

**Manual, only on an authorized disposable Windows desktop.** The monitor
can print window titles and controls from other applications. Close
unrelated applications, use synthetic labels and do not retain or share
a capture. Do not use personal collections.

From the repository root with the locked tools prepared:

```powershell
mise exec -- uv run --locked --isolated --package supermemo-mcp python scopes/supermemo-mcp/diagnostics/menu_info_monitor.py
```

The former `scripts/menu_info_monitor.py` is now under `diagnostics/`.
From a private source archive, install the matching package in a disposable
environment and run `python diagnostics/menu_info_monitor.py` from its
source root. The wheel alone does not contain the program.

1. Open a known, standard popup in a test window. Move over the menu.
   Compare its window/menu handles, count, item positions, flags, text
   and IDs with the expected values. Use at least one Unicode label.
2. Revisit the same pair. It should not redraw. Move to an ordinary
   window and expect the waiting screen once. Reopen the menu and
   expect a new display.
3. Press Ctrl+C and check that polling stops. Close the disposable
   session. Treat inferred owners and control names as hints, not
   authoritative identifiers.
