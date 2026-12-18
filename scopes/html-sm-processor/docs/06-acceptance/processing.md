# Processing acceptance

The [source project](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/private/app/html-sm-processor)
and its existing [scenarios](../../tests/test_html_processing_scenario.py) are
the migration baseline. Keep the application private and retain the
[project's license and Python support](../../pyproject.toml).

## HTML-001

Refines [HTML-001](../03-requirements/processing.md#html-001) via [d2l_ai_filter_mdl_tab](../../src/html_sm_processor/specialized_processor.py): retain only the selected framework panel within the lesson.

Predicate: Compare DOM content before and after one deterministic filter pass.

The d2l.ai filter keeps the lesson and selected PyTorch
panel without the other frameworks or site navigation.
## HTML-002

Refines [HTML-002](../03-requirements/processing.md#html-002) via [main](../../main.py): local math and inline diagrams become embedded or referenced PNGs without requesting a remote fallback.

Predicate: Check image signatures, local references and equation labels in one output document; this does not model remote availability.

Local inline math produces a PNG. The
[document test](../../tests/test_document.py) also checks the output HTML:
inline math is embedded, the equation number survives and display math
and embedded SVGs have local PNG references. It must not contact WebTeX.
This does not test a live site, TeX installation or remote fallback.
