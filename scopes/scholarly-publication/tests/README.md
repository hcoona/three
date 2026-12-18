# Publication checks

The [test project](pyproject.toml) pins Python 3.12.11 and the plugin's
dependency versions separately from the repository environment. It
requires uv access to that interpreter, the locked dependencies, the
pinned Agent Skills validator, [TLC tools](../../../repo/verification/README.md#run-from-the-repository-root)
and a working local Chromium-family browser.
Tests use synthetic publications and temporary working directories; no
source documents, model access or remote rendering service are required.

From the repository root, if your browser is not on PATH, set
`SCHOLARLY_PUBLICATION_BROWSER` to its executable path in the current
shell. Then run:

```sh
mise exec -- uv run --locked --project scopes/scholarly-publication/tests -m pytest scopes/scholarly-publication/tests
```

The [full CI check](../../../repo/tests/README.md#isolated-python-projects) creates
a fresh environment and checks collection, execution and exit status.
A missing browser leaves a coverage gap. Use a local browser installation;
the plugin and these tests do not provision one.

- [Packaging](test_validate_package.py): validate the 29-file closure,
  shared schema bytes and deployment ownership, including a real frozen
  install into a disposable checkout. [Tool checks](test_toolchain.py)
  exercise the reference validator and type checker with the test lock.
- [Reconstruction](test_reconstruct_pdf.py): compare extraction and
  replay on synthetic PDF inputs.
- [Assembly](test_assemble_print.py) and [render QA](test_audit_publication.py):
  exercise local rendering, file closure, evidence and formatting.
- On Windows the assembly suite also checks unrepresentable output paths
  and QA checks directory junctions. The FIFO scenario belongs to POSIX.
  The test classes define only the applicable platform methods. A Linux
  run does not cover the two Windows cases. A missing capability within
  a selected case still leaves a gap.

The [source suite](https://github.com/hcoona/three/tree/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/private/lib/scholarly-publication/tests)
used inline dependency declarations on its unittest files. Only the
shipped commands and standalone evaluation inputs retain their own
portable metadata. The repository checks use one pytest project.

For manual evaluations, paths in the [fixture definitions](evals/) are
relative to this `tests/` directory. Use a fresh disposable output path:
the generators replace an existing output directory. These fixtures are
not part of any APM deployment.
