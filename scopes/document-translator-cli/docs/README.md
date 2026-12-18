# Document Translator CLI

- app: [DOC-001](06-acceptance/cli.md#doc-001) — [test_published_output](../tests/test_launch.py)
- app: [DOC-002](06-acceptance/markdown.md#doc-002) — [MarkdownAwarePipelineProducesGoldenOutput](../tests/Hcoona.DocumentTranslatorCli.Tests/MarkdownGoldenFixtureTests.cs)

Start with the [CLI and offline checks](../README.md). Both capabilities
belong to the same executable. The baseline excludes Markdown-aware parsing,
not all Markdown input: the extended routing contract selects `auto`,
`aware` or `legacy`. Preserve the whole-document path, failure handling
and output guarantees for other formats.

| Capability | Requirements | Architecture | Implementation and acceptance |
| --- | --- | --- | --- |
| Single document | [Baseline](03-requirements/baseline.md) | [Service and CLI](02-architecture/baseline.md) | [Design](05-design/baseline.md), [acceptance](06-acceptance/cli.md#doc-001) |
| Markdown | [Protected content and routing](03-requirements/markdown.md) | [Parsing and validation](02-architecture/markdown.md) | [Design](05-design/markdown.md), [acceptance](06-acceptance/markdown.md#doc-002) |

The [original records](https://github.com/hcoona/three/tree/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/private/app/document-translator-cli/docs)
supply the baseline. Phase names in the detailed designs describe dependencies,
not delivery status. Use the [repository workflow](../../../repo/docs/01-governance/traceability.md#from-intent-to-acceptance)
to evaluate changes. A plan is not evidence of successful execution.
