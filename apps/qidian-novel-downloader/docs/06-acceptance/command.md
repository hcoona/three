# Command acceptance

## QIDIAN-001

[Launch the published application](../../tests/test_launch.py) with
a temporary home and no configuration. Help must list download, login
and info. Reject an unknown option without creating a configuration.
A non-runnable build must fail even if the
[parser suite](../../tests/Hcoona.QidianNovelDownloader.Tests/CliFactoryTests.cs)
passes. Use the [offline validation procedure](../../README.md#validation);
the checks do not establish live site behavior.
