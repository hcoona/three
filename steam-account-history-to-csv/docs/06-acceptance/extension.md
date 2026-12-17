# Extension acceptance

Run [the Node checks](../../../tests/README.md#nodejs-workspaces) in a clean
standalone clone. No account or extension store is needed.

## CSV-001

The [DOM test](../../tests/export.test.mjs) invokes the installed content
script definition on synthetic markup twice. Expect one button, no early
download, then one UTF-8 CSV with the correct two-level headings, escaped
quotes and non-ASCII text. This is not a browser installation test.

## CSV-002

[Check the archives](../../tests/verify-archives.mjs) in a disposable
build with no old ZIPs. Require one archive per browser with the expected
manifest version. Rebuild Firefox from only the reviewer sources, frozen
workspace and submitted version. Every extracted file must match. Removing
the lock or a build input must break this check, not just store submission.
