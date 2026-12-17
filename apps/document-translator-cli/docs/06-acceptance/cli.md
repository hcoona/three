# Document translation acceptance

## DOC-001

Follow the [requirements](../03-requirements/baseline.md) and
[offline suite](../../tests/Hcoona.DocumentTranslatorCli.Tests/ProgramTests.cs).
The [published command](../../tests/test_launch.py) must return help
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
