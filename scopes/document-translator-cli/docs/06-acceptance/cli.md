# Document translation acceptance

## DOC-001

Refines [DOC-001](../03-requirements/baseline.md#doc-001) via [WriteAsync](../../src/AtomicOutputWriter.cs): file preparation stutters; the successful move is the commit. The [observation contract](../04-contracts/output.md) maps the published CLI's exit and visible files to the model.

TLA+: [Commit](../../specs/OutputCommit.tla) → [NoPartialOutput](../../verification/OutputOracle.cfg)

Assume one writer, an unchanged destination until commit and a same-directory
move with atomic visibility. Initially the file is absent or holds prior
bytes. Creating, copying and flushing a private temporary file leave the
destination unchanged. Model preflight failure, observed cancellation and
a failed move as rejection; no cancellation after commit can turn success
into failure. This does not promise crash durability or cleanup under
filesystem failure. Compare [the native cases](../../tests/Hcoona.DocumentTranslatorCli.Tests/ProgramTests.cs)
for cancellation on either side of the commit.

The [finite tests](../../tests/test_model.py) require 17 distinct states and
the [negative control](../../verification/ExposePartial.cfg) must violate
`NoPartialOutput`. Completion assumes weak fairness of the finite steps;
it is not a timing guarantee about the environment.

Follow the [requirements](../03-requirements/baseline.md) and
[offline suite](../../tests/Hcoona.DocumentTranslatorCli.Tests/ProgramTests.cs).
The [published command](../../tests/test_launch.py) must match the ten
terminal observations from [OutputOracle](../../verification/OutputOracle.tla)
(26 states). This requires a temporary filesystem supporting hard links.
The comparison uses synthetic local inputs and does not claim to observe
every intermediate write or a real translation. The command must return help
and reject an unknown option with exit code 2 without calling a service.
A class library is not a working CLI. Live success with each authentication
method requires separate authorization and evidence.

### Expected results

1. `translate` with a valid file, endpoint, target language, and selected authentication credentials writes a translated file to the output path.
2. Missing input file exits non-zero without calling Azure.
3. Missing endpoint or required authentication credentials exits non-zero without printing secrets.
4. Service errors show Azure error code and message when available.
5. Existing output files are overwritten only when `--force` is provided.
6. Files over 10 MB fail validation without calling Azure.
7. Unsupported extensions fail validation without calling Azure.
8. API key authentication succeeds when `--auth-mode api-key` and a valid key are provided.
9. Entra ID authentication succeeds when `--auth-mode entra-id` and a valid Azure Identity credential are available.
