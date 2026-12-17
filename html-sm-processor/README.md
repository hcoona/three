# HTML for SuperMemo Processor

This private application prepares HTML for SuperMemo. From the repository
root, run:

```sh
mise exec -- uv run --locked python html-sm-processor/main.py lesson.html --output_directory out
mise exec -- uv run --locked pytest html-sm-processor/tests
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

## Acceptance

The [source project](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/app/html-sm-processor)
and its existing [scenarios](tests/test_html_processing_scenario.py) are
the migration baseline. Keep the application private and retain the
[project's license and Python support](pyproject.toml).

- **HTML-001:** The d2l.ai filter keeps the lesson and selected PyTorch
  panel without the other frameworks or site navigation.
- **HTML-002:** Local inline math produces a PNG. The
  [document test](tests/test_document.py) also checks the output HTML:
  inline math is embedded, the equation number survives and display math
  and embedded SVGs have local PNG references. It must not contact WebTeX.
  This does not test a live site, TeX installation or remote fallback.
