# Renderer acceptance

## HEXO-001

[Build and install the tarball](../../tests/packed-artifact.test.ts)
in a consumer. Check the runtime entry points, TypeScript declarations,
license files and rendered HTML. Unexpected distribution files, broken
exports and missing types must fail. The [linked example](../../tests/validate-linked-example.mjs)
also checks that omitting the parent build does not silently produce a
valid site. Run both through [the workspace](../../../tests/README.md#nodejs-workspaces).
Keep the [model suite](../../tests/test_models.py) separate from consumer observations.
