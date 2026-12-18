# Document Translator CLI

A private .NET application that translates a local document to a local
output file. Markdown-aware translation protects syntax while translating
text segments. The whole-document path delegates supported formats to the
service. See the [capability map](docs/README.md) for routing and limits.

From the repository root, display the command contract without sending
a document:

```sh
mise exec -- dotnet run --project scopes/document-translator-cli/src/DocumentTranslatorCli.csproj -c Release -p:RestoreLockedMode=true -- translate --help
```

A real translation can send content to Azure and incur charges. The
offline tests use controlled clients and synthetic inputs. Do not put
real documents or credentials in test fixtures or command examples.

## Verification

Run `mise exec -- uv run --locked -m repo.scripts test-dotnet`. For a focused
run use `mise exec -- dotnet test --project scopes/document-translator-cli/tests/Hcoona.DocumentTranslatorCli.Tests/Hcoona.DocumentTranslatorCli.Tests.csproj -c Release -p:RestoreLockedMode=true`.

- [Program tests](tests/Hcoona.DocumentTranslatorCli.Tests/ProgramTests.cs)
  check validation, route selection, output preservation and exit codes.
- [Golden examples](tests/Hcoona.DocumentTranslatorCli.Tests/MarkdownGoldenFixtureTests.cs)
  check requests, translated bytes and protected content. Pass the
  fixture name to xUnit, not the object, so [every row is discoverable](https://github.com/hcoona/three/issues/2550).
- [Response tests](tests/Hcoona.DocumentTranslatorCli.Tests/AzureTextTranslationClientTests.cs)
  check the client boundary. They do not establish live service availability
  or authorize an upload.
