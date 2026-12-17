# PNGCS verification

Run `mise exec -- uv run --locked pytest libraries/Hjg.Pngcs/tests`.
The [consumer](fixtures/Program.cs.in) references only the new local package
in an empty package cache. It writes a tiny RGB image, reads it row by row
and compares shape and samples. This is a smoke test, not full coverage of
interlacing, malformed images, metadata or every bit depth.

[Hjg.Pngcs.ManualTests](Hjg.Pngcs.ManualTests/MainProgram.cs) is an
interactive console program. The [native check](../../../tests/README.md#native-net-suites)
builds it but cannot infer a PngSuite result. To run it from the repository
root, substitute a fresh directory outside the checkout for `../png-run`:

```sh
mise exec -- dotnet build libraries/Hjg.Pngcs/tests/Hjg.Pngcs.ManualTests/Hjg.Pngcs.ManualTests.csproj -c Release -p:RestoreLockedMode=true --artifacts-path ../png-run
```

Put a separately obtained, verified PngSuite corpus in
`../png-run/testsuite1/`. The [old helper](https://github.com/hcoona/three/blob/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/tests/public/lib/Hjg.Pngcs.ManualTests/Copy-ToLocalPngSuite.ps1)
downloaded a ZIP over HTTP. The new checkout does not fetch it.
From `../png-run`, run `dotnet bin/Hjg.Pngcs.ManualTests/release/Hjg.Pngcs.ManualTests.dll`
with the selected runtime. Check the error count **and** a nonempty input
count; the banner alone can report success for zero files
([#2544](https://github.com/hcoona/three/issues/2544)).
