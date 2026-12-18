# Qidian Novel Downloader

This directory contains the formal C# implementation of the private Qidian downloader described in the [requirements](docs/03-requirements/downloader.md) and informed by the [retired Playwright prototypes](https://github.com/hcoona/three/tree/a1f4f7266f153525212e637bed6f12272623a679/src/lab/qidian-novel-downloader).

## Implementation choices

The implementation follows the repository's standard .NET private-app pattern and uses:

- `.NET Generic Host` for startup, DI, configuration, and logging.
- `System.CommandLine` for command parsing.
- `Microsoft.Playwright` for browser automation.
- A dedicated Playwright persistent profile directory for reusable session state.
- File-based cache and log storage under a tool-managed local state root.

The design intentionally follows the production direction validated by the lab:

- headless browser by default for `download` and `info`
- visible browser for `login`
- browser fallback order of Microsoft Edge, Google Chrome, then Playwright Chromium

## Local state layout

By default, the app stores local state under:

- Windows: `%LOCALAPPDATA%\Hcoona\QidianNovelDownloader`
- Linux/macOS: `~/.local/share/hcoona/qidian-novel-downloader`

The state root contains:

- `config.json`
- `browser-profile/`
- `cache/`
- `logs/`
- `output/`

## Configuration

The tool-managed config file is JSON so it aligns with current .NET Generic Host and configuration-provider guidance from Microsoft Learn.

Example `config.json`:

```json
{
    "Logging": {
        "LogLevel": {
            "Default": "Information"
        }
    },
    "Qidian": {
        "browserPath": null,
        "browserProfileDir": null,
        "outputDir": null,
        "readingSpeed": 5000,
        "minimumRequestDelaySeconds": 5,
        "maximumRequestDelaySeconds": 12,
        "retryCount": 3,
        "catalogCacheTtlHours": 24,
        "defaultBooks": ["1045928363"]
    }
}
```

If `config.json` is absent, the app still runs.

## Commands

```text
download [books...] [--dry-run] [--overwrite] [--browser-path <path>] [--browser-profile-dir <dir>] [--output-dir <dir>]
login [--browser-path <path>] [--browser-profile-dir <dir>]
cache-clear [book] [--catalog-only]
info <book> [--browser-path <path>] [--browser-profile-dir <dir>]
```

Book arguments accept either:

- a numeric Qidian book id
- `https://www.qidian.com/book/{bookId}`

## Validation

Run `mise exec -- uv run --locked -m repo.scripts test-dotnet` from the
repository root. The [xUnit project](tests/Hcoona.QidianNovelDownloader.Tests/Hcoona.QidianNovelDownloader.Tests.csproj)
uses temporary files and simulated browser interactions. The checks
require neither a browser installation nor access to the service.
They cover local configuration, cache and Markdown output, not live
site behavior. `download --dry-run` is not an offline test.

## Optional browser installation

If an authorized interactive run needs Playwright Chromium rather than a
system browser, build the [project](src/QidianNovelDownloader.csproj)
and use its version-matched installer. From the repository root:

```powershell
mise exec -- dotnet build scopes/qidian-novel-downloader/src/QidianNovelDownloader.csproj -p:RestoreLockedMode=true
pwsh ./scopes/qidian-novel-downloader/src/bin/Debug/net11.0/playwright.ps1 install chromium
```

The [technical notes](docs/05-design/technical-notes.md) retain the
original research and distinguish it from current requirements.
Source: [Three](https://github.com/hcoona/three/tree/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/private/app/qidian-novel-downloader).
