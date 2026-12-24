# PNGCS verification

Run `mise exec -- uv run --locked pytest scopes/Hjg.Pngcs/tests`.
The [consumer](fixtures/Program.cs.in) references only the new local package
in an empty package cache. It writes a tiny RGB image, reads it row by row
and compares shape and samples. This is a smoke test, not full coverage of
interlacing, malformed images, metadata or every bit depth.

## Registered chunks

[PNG-002](../docs/06-acceptance/chunks.md#png-002) uses a second
[consumer](fixtures/Overlay.cs.in) of that same archive in a fresh package
directory. Its prefix is the unmodified [editor chunk class](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/PngChunkSVGI.cs)
([GPL-3.0-or-later](../../../COPYING), [MIT attribution](fixtures/LICENSE.MIT.txt)).
It is a test input, not shipped in the library. The additional client
uses synthetic PNG images, not SVG rendering or a Windows desktop.

Run the whole directory as above. The package and TLC cases independently
check [the same rows](../verification/chunks.json). In a disposable copy
make the delegate overload of `FactoryRegister` do nothing: the old RGB
round trip and PNG bytes can still match, but the new client gets an
unknown chunk instead of the registered type. Restore before retesting.

## Interactive suite

[Hjg.Pngcs.ManualTests](Hjg.Pngcs.ManualTests/MainProgram.cs) is an
interactive console program. The [native check](../../../repo/tests/README.md#native-net-suites)
builds it but cannot infer a PngSuite result. To run it from the repository
root, substitute a fresh directory outside the checkout for `../png-run`:

```sh
mise exec -- dotnet build scopes/Hjg.Pngcs/tests/Hjg.Pngcs.ManualTests/Hjg.Pngcs.ManualTests.csproj -c Release -p:RestoreLockedMode=true --artifacts-path ../png-run
```

Put a separately obtained, verified PngSuite corpus in
`../png-run/testsuite1/`. The [old helper](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/tests/public/lib/Hjg.Pngcs.ManualTests/Copy-ToLocalPngSuite.ps1)
downloaded a ZIP over HTTP. The new checkout does not fetch it.
From `../png-run`, run `dotnet bin/Hjg.Pngcs.ManualTests/release/Hjg.Pngcs.ManualTests.dll`
with the selected runtime. Check the error count **and** a nonempty input
count; the banner alone can report success for zero files
([#2544](https://github.com/hcoona/three/issues/2544)).
