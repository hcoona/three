# Extension acceptance

Run [the Node checks](../../../../repo/tests/README.md#nodejs-workspaces) in a clean
standalone clone. No account or extension store is needed.

## CSV-001

Refines [CSV-001](../03-requirements/extension.md#csv-001) via [insertExportButton](../../src/entrypoints/account-history.content.ts): the element ID guards repeat installation; each click on the sole button triggers one local download.

TLA+: [Install](../../specs/ExportButton.tla) → [OneControl](../../verification/ActivationOracle.cfg)

Start without a control. Interleave up to two activations and two clicks
on a stable page. Further activations leave the visible control unchanged.
Clicks count local downloads, not browser confirmation or writes to disk.
The [activation observer](../../verification/ActivationOracle.tla) retains
all ten prefixes, including the empty prefix. The [contract](../04-contracts/activation.md)
binds those observations to a fresh page for each of the three orderings.
A listener that works only once must fail on the second click.

The [finite tests](../../tests/test_model.py) require 7 distinct states and
the [negative control](../../verification/DuplicateControl.cfg) must violate
`OneControl`. Completion assumes weak fairness of the finite steps;
it is not a timing guarantee about the environment.

The [DOM test](../../tests/export.test.mjs) runs the actual content script
on synthetic markup. Expect one button, no early
download, then one UTF-8 CSV with the correct two-level headings, escaped
quotes and non-ASCII text. This is not a browser installation test.

## CSV-002

Refines [CSV-002](../03-requirements/extension.md#csv-002) via [includeSources](../../wxt.config.ts): the reviewer gets the workspace lock and build inputs needed to recreate the submitted Firefox extension.

Predicate: Compare extracted files byte for byte for fixed build inputs and version. Store publication is not tested.

[Check the archives](../../tests/verify-archives.mjs) in a disposable
build with no old ZIPs. Require one archive per browser with the expected
manifest version. Rebuild Firefox from only the reviewer sources, frozen
workspace and submitted version. Every extracted file must match. Removing
the lock or a build input must break this check, not just store submission.
