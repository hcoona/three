# Activation and click observations

[CSV-001](../03-requirements/extension.md#csv-001) concerns one stable
document with a supported table. An activation (`I`) calls the content
script's entry point again on that document. A click (`C`) is possible
only after activation and dispatches the control's click handler.
Observe the number of controls in the DOM and the cumulative number
of download requests, including before any events.

With two activations and two clicks, all complete histories are
`IICC`, `ICIC` and `ICCI`. The [observer](../../verification/ActivationOracle.tla)
retains input prefixes: `IIC` and `ICI` end with the same counters, but
a listener attached again after a click could behave differently.
Forgetting the prefix must recover a step of the original model.

The Python and Node suites run in separate checkouts. Use the same
[finite examples](../../tests/fixtures/activation.json) as input to
both. The model suite must independently enumerate the required prefixes
and exactly reproduce the table from a fresh TLC run. Vitest must replay
all three histories on separate synthetic pages, checking the controls,
requests and payload after each step. Passing one suite alone does not
establish agreement. The table contains expectations, never run results.

The API boundary is an anchor click for a local Blob, not successful
browser persistence. Neither the abstract model nor JSDOM establishes
what a store, a live account page or a browser will do.
