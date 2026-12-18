# Command acceptance

## QIDIAN-001

Refines [QIDIAN-001](../03-requirements/downloader.md#qidian-001) via [Main](../../src/Program.cs): the host passes normalized arguments to the root command and returns its exit code.

Predicate: Check help, status and absence of configuration in an empty home; this tests one invocation, not a live site or session.

[Launch the published application](../../tests/test_launch.py) with
a temporary home and no configuration. Help must list download, login
and info. Reject an unknown option without creating a configuration.
A non-runnable build must fail even if the
[parser suite](../../tests/Hcoona.QidianNovelDownloader.Tests/CliFactoryTests.cs)
passes. Use the [offline validation procedure](../../README.md#validation);
the checks do not establish live site behavior.
