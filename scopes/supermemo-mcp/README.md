# SuperMemo MCP

Private Python helpers for the SuperMemo 18/19 automation investigation.
Despite its historical name this package does **not** provide an MCP
server or a console entry point. Do not publish it.

- `supermemo_mcp.find_sm_processes()` selects one observed `sm18.exe` or
  `sm19.exe`, returns `None` if absent and raises `RuntimeError` if ambiguous.
- The source-only `diagnostics/menu_info_monitor.py` uses the installed
  Windows wrapper. It displays standard popups under the pointer,
  including those from **other** applications. It does not call the
  process selector. Use only a disposable Windows desktop with permission;
  the output can include sensitive titles. See `diagnostics/README.md`
  in the source distribution for the manual procedure.

The private package requires Python 3.12 or later and is licensed under
GPL-3.0-or-later. The repository uses a separately locked development
interpreter. See the [upstream project notes](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/src/private/app/supermemo-mcp/README.md#operational-knowledge-and-sources)
for the original research context; observations are not verified UI
contracts or permission to access real data.
