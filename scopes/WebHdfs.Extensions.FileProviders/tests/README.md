# WebHDFS verification

The [native tests](../../../repo/tests/README.md#native-net-suites) use in-memory
HTTP transports by default. In particular, the three
[file scenarios](WebHdfs.Extensions.FileProviders.UnitTest/UnitTestFileInfo.cs) now check
real assertions on controlled responses instead of returning early
when unconfigured ([#2543](https://github.com/hcoona/three/issues/2543)).
No cluster, credentials or local configuration are needed.

For a separate, explicitly authorized live check, build the test project
in a **different artifacts directory** with `-p:WebHdfsLiveTests=true`.
The live build of those scenarios requires `NameNodeUri`, `DirectoryPath`,
`FilePath` and `NotExistingPath`. An incomplete configuration fails setup.
Keep environment settings and any local `config.dev.ini` private. Never
present an offline result as a live observation.

Run `mise exec -- uv run --locked pytest scopes/WebHdfs.Extensions.FileProviders/tests`
to verify the package, the [model bounds](../docs/05-design/provider-semantics.md#finite-tla-model-suite)
and nine specific counterexamples. These checks model protocol outcomes;
they do not establish the behavior of a particular server.

Only the two exhaustive polling searches use four TLC workers and
the [final temporal check](../../../repo/docs/05-design/pytest.md#tlc-inputs).
Keep the full graph and all six temporal branches for
[quiescent notification](../verification/PollingChangeTokenLiveness.cfg).
All nine fault cases remain single-worker runs. This changes neither
pytest enrollment nor the model bounds.
