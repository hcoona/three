# Renderer acceptance

## HEXO-001

Refines [HEXO-001](../03-requirements/renderer.md#hexo-001) via [asciidoctorRenderer](../../src/core/renderer.ts): a successful asynchronous render resolves to HTML through each supported import, not to the printed representation of a promise.

TLA+: [Outcome](../../specs/PostPipeline.tla) → [ExecutionModeLaw](../../verification/PostPipeline.cfg)

[Build and install the tarball](../../tests/packed-artifact.test.ts)
in a consumer. Check the runtime entry points, TypeScript declarations,
license files and rendered HTML. Unexpected distribution files, broken
exports and missing types must fail. The [linked example](../../tests/validate-linked-example.mjs)
also checks that omitting the parent build does not silently produce a
valid site. Run both through [the workspace](../../../../repo/tests/README.md#nodejs-workspaces).
Keep the [model suite](../../tests/test_models.py) separate from consumer observations.
