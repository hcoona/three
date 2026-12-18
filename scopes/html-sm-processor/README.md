# HTML for SuperMemo Processor

This private application prepares HTML for SuperMemo. From the repository
root, run:

```sh
mise exec -- uv run --locked python scopes/html-sm-processor/main.py lesson.html --output_directory out
mise exec -- uv run --locked pytest scopes/html-sm-processor/tests
```

Use trusted inputs only. URLs and remote images can require network access.
If local math rendering fails, the application can send the formula to
CodeCogs. Don't use sensitive input. For the known issue with SVG files
beside local HTML, see [#2538](https://github.com/hcoona/three/issues/2538).

## Behavior

1. Convert SVG into PNG.
2. Render math into PNG.
    1. `<span class="math">`: Inlined math.
    2. `<div class="math">`: Standalone math, need to extract text excluding `<span>` inside.
3. Remove 3 other tabs (specialized for d2l.ai): `<div id="mxnet-1-0">`, `<div id="tensorflow-1-2">` and `<div id="paddle-1-3">`.

## Note

`cairosvg` needs the Cairo native library (on Windows, its DLL must be in `PATH`).

See [verification and limitations](docs/README.md).
