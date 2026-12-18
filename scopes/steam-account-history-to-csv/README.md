# Steam Account History to CSV

This is a lightweight browser extension that converts the Steam account history table into CSV for further analysis in Excel. For end-user installation and usage instructions, see [`README.user.md`](README.user.md).

## Browser store publishing checklist

### Chrome Web Store

- Before submission, verify the packed extension works locally and double-check the `manifest.json` fields such as `name`, `version`, `icons`, and `description`. Every release must bump the manifest version, and the manifest has to live at the root of the ZIP archive. See [“Prepare to publish”](https://developer.chrome.com/docs/webstore/prepare).
- The developer console accepts ZIP uploads only. Once the package is uploaded, the manifest metadata shown in the “Package” tab becomes read-only—you must update the manifest locally and re-upload to change it. See [“Publish in the Chrome Web Store”](https://developer.chrome.com/docs/webstore/publish).

### Firefox Add-ons (AMO)

- AMO expects all extension files (`manifest.json`, scripts, icons, etc.) to be zipped directly into `.zip/.xpi/.crx` without wrapping the parent directory. Mozilla recommends `web-ext build`, which ignores common junk such as `.git`. See [“Package your extension”](https://extensionworkshop.com/documentation/publish/package-your-extension/).
- Each upload is automatically validated (200 MB maximum). If the submission contains minified or obfuscated code, you must attach a readable source package for review. See [“Submitting an add-on”](https://extensionworkshop.com/documentation/publish/submitting-an-add-on/).

### Microsoft Edge Add-ons

- Publishing to the Microsoft Edge Add-ons store requires a Partner Center developer account and a working prototype of the extension. See [“Publish Microsoft Edge extensions”](https://learn.microsoft.com/en-us/microsoft-edge/extensions/publish/publish-extension).
- The uploaded ZIP must include `manifest.json`, icons, and every runtime asset. Make sure manifest fields (`name`, `description`, `short_description`, etc.) match what you intend to display in the store listing. The submission wizard walks through uploading the package, selecting markets, filling out properties/listing texts, and providing testing notes. See [the same article](https://learn.microsoft.com/en-us/microsoft-edge/extensions/publish/publish-extension).

All three storefronts require thorough local testing before submission and generally expect a clear privacy disclosure plus demo credentials when applicable.

### Store dashboard metadata

Chrome Web Store, Firefox Add-ons (AMO), and Microsoft Edge Add-ons render dashboard-configured listing fields rather than the Markdown files bundled inside the extension ZIPs:

- **Summary and description:** Keep localized dashboard summaries and descriptions aligned with the extension's single purpose (exporting the visible `https://store.steampowered.com/account/history/` table to CSV locally in the browser).
- **Homepage / website URL:** Point to the end-user guide (`https://github.com/hcoona/three/blob/main/src/public/lib/steam-account-history-to-csv/README.user.md`) rather than the monorepo root or developer README.
- **Support / issue tracker URL:** Point to `https://github.com/hcoona/three/issues`.
- **Privacy policy URL:** Point to the publicly hosted URL serving [`PRIVACY.md`](PRIVACY.md).
- **Certification notes vs. release changelog:** Microsoft Edge Partner Center submission `notes` (`POST /submissions` `{"notes": ...}`) are strictly **Notes for certification testers**, not user-facing release notes. Maintain user-visible release history in [`CHANGELOG.md`](CHANGELOG.md) (and AMO's dedicated release-notes field when applicable).

### Local verification

The [original source](https://github.com/hcoona/three/tree/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/steam-account-history-to-csv)
defines the build baseline. The current workspace does not publish to stores.
From the repository root run `mise exec -- uv run --locked -m repo.scripts test-node`
on a clean commit. [Version and WXT checks](tests/wxt-build.test.mjs) verify
manifest versions and Firefox declarations. [The export check](tests/export.test.mjs)
uses a synthetic table without opening a real account. The
[archive check](docs/06-acceptance/extension.md#csv-002) runs after
the build in each disposable checkout. It uses Python's standard ZIP
reader and the locked Node tools. These checks do not
qualify a store submission or a live browser session.

## Build & package

This package is built with [WXT](https://wxt.dev). WXT generates `manifest.json` from `wxt.config.ts` and the `src/entrypoints/*` files.

The [exact-version pnpm patch](patches/@wxt-dev__auto-icons@2.0.0.patch) makes the `@wxt-dev/auto-icons` 2.0.0 generator await icon-directory creation before Sharp writes PNG files. Remove the patch once a published version includes the fix. [Upstream bug report](https://github.com/wxt-dev/wxt/issues/1839#issuecomment-7337743132)

There is no checked-in `manifest.json` file. WXT generates icons from `src/assets/icon.png`.

Versioning is driven by Nerdbank.GitVersioning (NBGV):

- `manifest.version` is a browser-safe numeric dotted version derived from NBGV's `SimpleVersion` + `VersionHeight`.
- `manifest.version_name` keeps the full stamped NBGV version string (for display in extension UIs).

### Install

From the root, run `mise exec -- pnpm install --frozen-lockfile` before the commands below.
Use a clean standalone clone for Git-derived builds; see the [versioning limitation](../../repo/verification/component-layout.md#git-derived-metadata).
Run the package commands below from `scopes/steam-account-history-to-csv/`. This package also has a `postinstall` hook that runs `wxt prepare` to generate local type definitions.

### Dev

- `pnpm dev` (Chrome)
- `pnpm dev:firefox`
- `pnpm dev:edge`

### Build

- `pnpm build` (Chrome MV3)
- `pnpm build:firefox` (Firefox MV2)
- `pnpm build:edge` (Edge MV3)

Build outputs are written to `.output/`.

### Package (ZIP)

- `pnpm zip` (Chrome)
- `pnpm zip:firefox`
- `pnpm zip:edge`

Zips are created under `.output/`. Verify the intended build before any separate store submission.

### Rebuild from the AMO sources archive

`pnpm zip:firefox` also writes the `-sources.zip` archive submitted to AMO. It holds this package with the workspace root files it needs, including `pnpm-lock.yaml`. To rebuild the Firefox extension from it on Linux or macOS:

1. Use the Node.js 26 and pnpm versions pinned in the archive's `mise.lock`.
2. From the extracted archive root, install the locked dependencies:

    ```sh
    pnpm install --frozen-lockfile --ignore-scripts --filter 'steam-account-history-to-csv...'
    ```

3. NBGV derives the manifest version from Git history, which the archive does not carry. Pass the `version` of the submitted `manifest.json` instead:

    ```sh
    BROWSER_EXTENSION_VERSION=<submitted version> \
      pnpm --dir scopes/steam-account-history-to-csv exec wxt build -b firefox
    ```

4. Compare `scopes/steam-account-history-to-csv/.output/firefox-mv2/` with the contents of the submitted Firefox zip.
