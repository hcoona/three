# Synthetic Data and System-Detection Protocol

## Authority, scope and evidence boundaries

This record is the protocol that
[OMR-REQ-021 through OMR-REQ-025](requirements.md#synthetic-training-data-engine-and-system-detection-benchmark)
require for W4 ([Issue #1491](https://github.com/hcoona/three/issues/1491),
with sub-issues [Issue #1493](https://github.com/hcoona/three/issues/1493)
W4a, [Issue #1494](https://github.com/hcoona/three/issues/1494) W4b,
[Issue #1495](https://github.com/hcoona/three/issues/1495) W4c, and
[Issue #1496](https://github.com/hcoona/three/issues/1496) W4d) and W5
([Issue #1497](https://github.com/hcoona/three/issues/1497)). Its consumers
are W4 and W5 implementers, their independent reviewers, and downstream W6
([Issue #1498](https://github.com/hcoona/three/issues/1498)) through W8
([Issue #1500](https://github.com/hcoona/three/issues/1500)) training and
workflow workstreams. With the W4 Stage S3 proof (`w4-w5-formal-2`,
[#1491 comment 7130836402](https://github.com/hcoona/three/issues/1491#issuecomment-7130836402),
owner acceptance in
[#1491 comment 7138762309](https://github.com/hcoona/three/issues/1491#issuecomment-7138762309))
and W5 system-detection and assembly benchmarks (`w4-w5-formal-w5-traindev` and
`w4-w5-formal-w5-locked92`,
[#1497 comment 7130837035](https://github.com/hcoona/three/issues/1497#issuecomment-7130837035),
owner acceptance in
[#1497 comment 7138763006](https://github.com/hcoona/three/issues/1497#issuecomment-7138763006))
accepted at `main` commit `abef22536dbd82ca654fa7cd599204c4e59efd62` and their
[PR #1752](https://github.com/hcoona/three/pull/1752)
[Delivery Wave](../../../../../docs/delivery-wave.md) entry retired, this
protocol does not itself grant work: any new external installation, network
download, batch synthetic rendering (including the deferred `20k`–`50k`-page
bulk pilot), detector training, or private-page execution requires a new
accepted Delivery Wave entry.

When authorized by an accepted [Delivery Wave](../../../../../docs/delivery-wave.md)
entry, this record governs:

- external rendering, rasterization and experimental system-detection package
  or CLI installation and optional `nc_sa` symbolic corpus acquisition;
- symbolic corpus intake, `rights_variant` partitioning, piano filtering,
  `TEST` exclusion and canonical normalization (W4a);
- seeded performance-annotation injection and unlabeled clutter policy (W4b);
- dual-engine (`MuseScore 4.x` and `Verovio 6.x`) layout-matched batch
  rendering, coordinate extraction and `>= 50`-piece round-trip label gates
  (W4c);
- `Tier R` restored-facsimile residue degradation, co-warped `14.0 px` system
  crops, YOLO page box labels, `>= 100`-page throughput benchmarking and
  sim-to-real crop statistics (W4d);
- blind off-the-shelf system-detection benchmarking (`comb + DP`,
  `kobimusic/copisteria`, and isolated external `homr` CLI) and candidate
  carry-state system-assembly validation (W5);
- the separate [offline piano exercise check](#offline-piano-exercise-check)
  on programmatically written development material only, and a separately
  authorized [fixed-position comparison](#compare-original-and-resampled-inputs-at-known-positions);
- a separate [shared staff evidence check](#shared-staff-evidence)
  outside training and recognition evaluation, including separately
  bounded [Mutopia](#mutopia-snapshot) and
  [OpenScore quartet](#openscore-quartet-snapshot) snapshots and the
  separate [quartet context comparisons](#quartet-context-comparisons).

It does not re-specify the [Text Score 2 format](text-format.md), the W1
[comparison protocol](comparison-protocol.md), or the W2/W3
[evaluation and real-data alignment protocol](evaluation-protocol.md). Every
statement below distinguishes **source findings** (verified against immutable
public repositories or repository commits), **runtime observations** (measured
in earlier accepted runs), **inferences**, and **hypotheses**:

- Per [OMR-REQ-014](requirements.md#omr-req-014-evidence-separation), Stage S3
  renderer round-trip fidelity, crop-statistic alignment and rendering
  throughput are properties of the synthetic data engine on the tested inputs
  and tool versions; they do not establish trained recognizer accuracy,
  sim-to-real transfer or review-effort savings (deferred to W6).
- W5 system-detection missed/merged/split counts measure geometric page-box
  segmentation on the staged `92` restored US-Letter facsimile pages; they make
  no claim about raw `.heic` camera photos or downstream symbol-recognition
  accuracy.
- Per [OMR-REQ-015](requirements.md#omr-req-015-privacy-and-fixture-provenance),
  private paths, piece or book titles and copyrighted score content remain
  strictly local and read-only; public summaries report only aggregate metrics,
  `rights_variant` counts, book-group identifiers (`G1` through `G7`) and
  anonymized batch numbers (`gold-01` through `gold-23`).

## Environment, tool isolation and mutable-source rechecks

```mermaid
flowchart LR
  subgraph Repo["Repository uv Workspace (Python 3.14, locked)"]
    Intake["W4a Intake, TEST Exclusion & Canonicalizer"]
    Inject["W4b Seeded Annotation Injector"]
    Gate["W4c/W4d Round-Trip Gate, Tier R Degrader & Crop/Stats"]
    DetBench["W5 Blind comb+DP, Box Matcher & Carry-State Validator"]
  end
  subgraph Ext["Out-of-Worktree External Environments & State"]
    Corpora["Staged Public Corpora + Segregated Optional nc_sa / TRAIN_DEV"]
    MS["Host MuseScore 4.x CLI (-j / -S / -r 300)"]
    SynthVenv["DOWNLOADS/w4-synth-venv (Verovio 6.x + SVG/CV helpers)"]
    CopistaVenv["DOWNLOADS/w2-copista-venv (copisteria@2be4a9d8)"]
    HomrEnv["Isolated External homr CLI (uvx / w5-homr-venv, AGPL subprocess)"]
    Ledgers["w4-w5-download-ledger.json (15 GB) + w4-w5-run-ledger.jsonl"]
    RunOut["RUN_W4_W5 (segregated rights_variant manifests, crops, reports)"]
  end
  Corpora -->|read-only| Intake --> Inject
  Inject --> MS & SynthVenv
  MS & SynthVenv --> Gate --> RunOut
  CopistaVenv & HomrEnv -->|subprocess JSON/TXT boxes only| DetBench --> RunOut
  Ledgers --> SynthVenv & HomrEnv & RunOut
```

- **Host and repository workspace:** Windows or Windows + WSL2 host running the
  repository's locked Python `3.14` `uv` workspace (`musicdiff 6.0`,
  `music21 10.5.2`, `pillow`, `numpy`; local host profile observed in
  `w2-s0-formal-3` environment attestation summarized in
  [#1489 comment 7108805391](https://github.com/hcoona/three/issues/1489#issuecomment-7108805391)
  and
  [#1490 comment 7108804779](https://github.com/hcoona/three/issues/1490#issuecomment-7108804779),
  and re-recorded per run in `RUN/environment.json`). All `RUN` and `DOWNLOADS`
  paths lie outside every git worktree
  (`harness/records.py:check_outside_repository`).
- **Two-phase separation between metered provisioning (`setup-w4-w5`) and
  offline execution:**
    - **Phase 1 (`setup-w4-w5`, zero private inputs):** resolves exact wheel,
      checkpoint and optional corpus URLs, meters all HTTP `HEAD`/`GET` metadata
      and payload transfers in `DOWNLOADS/w4-w5-download-ledger.json` by
      reserving byte budgets atomically under a file lock before transfer,
      pre-warms any model checkpoints (including `homr`'s bundled/downloaded
      weights, `liebharc/homr@0dd86956` `homr/main.py#L489-L507`) on a synthetic
      repository fixture with **zero** access to private paths, and fails closed
      if any tool attempts an unmetered network fetch.
    - **Phase 2 (Stage S3 and W5 execution, strictly offline):** before exposing
      any private page or `private_traindev` score to an external subprocess,
      the supervisor verifies process-tree loopback-only network isolation
      (`unshare -rn` on Linux/WSL2 verified by probing that only `lo` exists
      with zero external interfaces and spawning with `close_fds=True`,
      aborting immediately before touching private inputs if process-tree
      network isolation cannot be established; public `permissive` / `nc_sa`
      synthetic score rendering runs offline on host Windows `MuseScore4.exe`
      under `.musescore.lock` and on `DOWNLOADS/w4-synth-venv` `Verovio` with
      process-group timeouts without `unshare`, while optional `private_traindev`
      re-rendering runs inside `unshare -rn`)
      alongside `HF_HUB_OFFLINE=1`,
      `TRANSFORMERS_OFFLINE=1`, `PIP_NO_INDEX=1`, and `UV_OFFLINE=1`. Each
      private-page subprocess runs inside an isolated network and PID namespace
      with an inner deadline wrapper
      (`unshare -rn --pid --fork --kill-child=SIGKILL -- timeout -s KILL 300s
<cmd>`), receiving a stripped environment plus only a single temporary
      page PNG inside an ephemeral scratch directory; `timeout -s KILL` runs as
      namespace PID `1` while the outer `unshare` wrapper remains alive (never
      signaled directly by the parent) so `proc.wait()` returns with
      `proc.returncode >= 0` only after `unshare` itself has reaped PID `1` and
      the kernel has completed PID-namespace teardown (`pid_namespaces(7)`). On
      exit, error or deadline, the **parent supervisor's `finally` block** waits
      (`<= 5.0 s` past the inner `timeout`) for `unshare` to exit with
      `proc.returncode >= 0` before deleting that scratch directory — if
      `unshare` has not exited, exited via signal (`proc.returncode < 0`), or
      directory removal fails within `5.0 s`, the supervisor retains the scratch
      directory untouched and aborts fail-closed. Captured `stdout`/`stderr` is
      passed through `harness/privacy.py:scrub_paths` and stripped of score
      titles before any diagnostic is written (`homr/main.py#L236-L250`).
- **Host MuseScore Studio 4 CLI (primary W4c renderer):**
    - Source findings in upstream `musescore/MuseScore` tags
      [`v4.7.6`](https://github.com/musescore/MuseScore/releases/tag/v4.7.6)
      (`96480d58445e3b24b230a3fe7d4725d639aa2eb3`) and
      [`v4.7.7`](https://github.com/musescore/MuseScore/releases/tag/v4.7.7)
      (`b750c43e316cf6a00e70451870b231b12f400bda`), `GPL-3.0` with font
      exception (`LICENSE.txt#L1-L20`):
        - `-j` (`--job`) accepts a JSON array of `{"in": "...", "out": [...]}`
          objects (`src/converter/internal/convertercontroller.cpp#L297-L407`);
          omitting a page selector on `"score.png"` emits `1`-based page files
          `score-1.png`, `score-2.png`, ... (`convertercontroller.cpp#L436-L459`).
        - `-S` (`--style`) loads an `.mss` style sheet before layout
          (`src/project/internal/notationproject.cpp#L198-L216`), and `-r`
          (`--image-resolution`, integer DPI; `--dpi` does not exist,
          `src/app/internal/commandlineparser.cpp#L88-L115`) sets raster DPI.
        - `.mpos` (measure boxes) and `.spos` (segment boxes) write
          `<score><elements><element id="..." x="..." y="..." sx="..." sy="..." page="..."/></elements><events>...</events></score>`
          (`src/notation/internal/positionswriter.cpp#L45-L135`), where `page`
          is **`0`-based** (`page="0"` corresponds to `score-1.png`) and
          coordinates use internal geometry multiplied by `12 * R / 1200` while
          untrimmed PNG rasters use `R / 1200`
          (`positionswriter.cpp#L148-L150`,
          `src/importexport/imagesexport/internal/pngwriter.cpp#L42-L64`). Thus
          **nominal untrimmed PNG pixels equal sidecar units divided by `12.0`**
          (`x_px = x / 12.0`, `y_px = y / 12.0`, `w_px = sx / 12.0`,
          `h_px = sy / 12.0`), provided `-T` (`--trim-image`) is **never**
          passed (`src/engraving/rendering/score/paint.cpp#L125-L130`).
    - Isolation and recheck: host upgrades are permitted without binary-hash or
      version allowlists; every run records exact MuseScore version and
      executable `SHA-256` (verifying binary immutability at formal run end),
      enforces the eight MusicXML preferences and `.musescore.lock` of the
      [comparison protocol](comparison-protocol.md#tools-and-environment),
      submits per-score `-j` batch jobs, and runs an
      automated single-page `.mpos / 12.0 <= 2.0 px` calibration check cached in
      `DOWNLOADS/.musescore-calibrated.json` for any `4.x` executable build not
      already covered by source verification (`4.7.7.261109195` with the
      verified executable digest). Require the exact version and executable
      digest for both verified builds and calibration results. Verification
      of MusicXML preferences alone cannot establish pixel calibration.
- **Isolated `w4-synth-venv` (`Verovio 6.x` secondary W4c renderer + CV/SVG
  stack):**
    - Source findings in upstream `rism-digital/verovio` tag
      [`version-6.4.1`](https://github.com/rism-digital/verovio/releases/tag/version-6.4.1)
      (`fbe8f4695ab0a123cb096e0cf92354b44f7a2fb8`, PyPI `verovio 6.4.1`,
      `LGPL-3.0-only` in `pyproject.toml#L5-L12` and `COPYING.LESSER#L1-L11`):
        - `verovio.toolkit()` provides `setOptions(dict)`, `loadData(str)`,
          `getPageCount()` and `1`-based `renderToSVG(pageNo)`
          (`bindings/python/verovio.pyi#L10-L46`). Verified layout options
          include `font` (`Leipzig`, `Bravura`, `Gootville`, `Leland`,
          `Petaluma`), `pageWidth`, `pageHeight`, `scale`, `breaks` (`auto`,
          `encoded`, `smart`), `svgBoundingBoxes`, `svgViewBox`, `pedalStyle`
          (`auto`, `line`, `pedstar`, `altpedstar`), `spacingLinear`,
          `spacingNonLinear`, `spacingStaff`, `spacingSystem`, `barLineWidth`,
          `staffLineWidth` and `stemWidth` (`src/options.cpp#L25-L57`,
          `#L1103-L1538`).
        - **Critical format and SVG geometry boundaries (source findings):**
          Verovio imports MusicXML (`src/toolkit.cpp#L664-L678`) but **does not
          export MusicXML** — `getMEI()` and `saveFile()` emit MEI only, and
          `setOutputTo("musicxml")` is unsupported
          (`src/toolkit.cpp#L932-L1068`, `src/options.cpp#L1991-L2030`). Its SVG
          writer emits `<g class="system">` and `<g class="measure">` containers
          inside a nested `definition-scale` `<svg viewBox="...">` and
          `<g class="page-margin" transform="translate(...)">` hierarchy
          (`src/svgdevicecontext.cpp#L550-L577`,
          `src/view_page.cpp`); mapping SVG bounding boxes to raster pixels must
          apply the full cumulative root-to-element SVG affine transform rather
          than raw local coordinates.
    - Installed into out-of-worktree `DOWNLOADS/w4-synth-venv` during
      `setup-w4-w5` alongside pinned wheels for SVG-to-PNG rasterization
      (`resvg_py` / `pyvips` / `pypdfium2`) and `opencv-python-headless` /
      `scipy`, recording exact package versions and wheel `SHA-256` digests in
      `RUN/environment.json` and accounting every fetched byte in
      `DOWNLOADS/w4-w5-download-ledger.json`.
- **Isolated W5 system-detection external tools:**
    - **`kobimusic/copisteria` (`Apache-2.0`):** reuses the staged
      `DOWNLOADS/w2-copista-venv` and `DOWNLOADS/w2-copista-cache` at pinned
      commit `2be4a9d88c15fd6b36fe7c97e0fa816f08804570` (`copista-28m` revision
      `44464d11234a22ba23634ec8eb1e31e3b012021a`), reading `Layout.systems` and
      `Layout.staves` (`src/copisteria/front.py#L64-L93`) via an offline
      out-of-process JSON worker receiving only a single page PNG path.
    - **`liebharc/homr` (`AGPL-3.0`, external CLI subprocess only):** source
      findings at [`v0.7.1`](https://github.com/liebharc/homr/tree/v0.7.1)
      (`0dd86956b15982c4e388029054920ce655a13886`, PyPI `homr 0.7.1`,
      `LICENSE#L1-L10`): CLI entrypoint `homr` (`pyproject.toml#L180-L181`)
      accepts `page.png --write-staff-positions` (`homr/main.py#L428-L482`),
      writing `<stem>.txt` rows `class cx cy width height` (`1` = grand staff,
      `0` = single staff) flattened across `MultiStaff` groups without group IDs
      and normalized to HOMR's internally border-cropped and resized image
      (`homr/main.py#L116-L146`, `homr/staff_position_save_load.py#L16-L42`),
      alongside `<stem>.musicxml` and `<stem>_teaser.png`
      (`homr/main.py#L236-L252`). Provisioned during `setup-w4-w5` into
      `DOWNLOADS/w5-homr-venv` (with checkpoints pre-cached and metered in
      `w4-w5-download-ledger.json`), and executed during W5 **strictly offline**
      as an external subprocess on one ephemeral scratch PNG copy cleaned up
      under the Phase-2 parent supervisor's `finally` rule above; repository
      code never imports or vendors any `homr` module.
- **Mutable-source recheck rule:** whenever any resolved wheel, package,
  checkpoint or corpus identity (`Verovio`, `resvg`, `copisteria`, `homr`, or
  staged corpora) differs from the source-verified pins recorded above,
  `setup-w4-w5` / preflight runs an automated contract and license recheck before
  admitting the asset (whereas host Windows `MuseScore 4.x` CLI upgrades are
  governed by the `4.x` version check, eight explicit MusicXML preferences when
  outside the [inspected preference series](comparison-protocol.md#source-basis),
  `.mpos / 12.0 <= 2.0 px` cached pixel calibration,
  and start/end binary provenance recording without blocking formal runs on a
  binary-hash allowlist):
    1. verifies the upstream repository/package license file and scope at the
       resolved commit/version (`LGPL-3.0-only` for Verovio, `Apache-2.0` for
       `copisteria`, `AGPL-3.0` CLI-only for `homr`, `CC0-1.0` / `CC-BY-4.0` /
       `CC BY-NC-SA 4.0` per `rights_variant`);
    2. runs a two-system synthetic repository fixture (including mixed `line`
       and `pedstar` pedal forms) checking CLI flags, Verovio MEI export +
       nested SVG `viewBox`/margin coordinate alignment (`<= 2.0 px`) and
       `musicdiff` round-trip behavior, and `homr` CLI offline invocation;
    3. stops fail-closed (or requires reverting to a verified digest) if any
       automated contract or license check fails; when automated checks pass on
       a changed wheel, checkpoint or corpus identity, attaches the recorded
       preflight check output and exact version/digest provenance to the
       governing W4/W5 protocol or results PR/Issue carrier for **independent
       `research-evidence-review` disposition**
       ([`GOV-011`](../../../../../docs/governance/governance-system.md#gov-011-separate-findings-from-disposition)),
       keeping that changed wheel/checkpoint/corpus pin out of formal Stage S3
       and W5 runs until accepted.

## W4a: Symbolic source intake, rights partitioning and TEST exclusion

1. **`rights_variant` physical partitioning:** every retained source entry and
   every downstream injected/rendered/degraded artifact is written under
   `RUN/synthetic/<rights_variant>/...` and carries `rights_variant` in its
   JSONL manifest row (`omr-synth-manifest-v1`):
    - **`permissive` (default Stage S3 backbone, `0` new corpus bytes):**
        - **OpenScore Lieder `v3.0.0`** (source finding: commit
          `f44e962a1ff85ddcc2f6f42bed3b0c529555ee15`, `CC0-1.0` in
          `LICENSE.txt#L1-L5` and `README.md#L158-L160`, Zenodo
          `10.5281/zenodo.15450144`), staged at `DOWNLOADS/Lieder-v3.0.0.zip`
          (`1,356` `.mscx` files). Exported to MusicXML via host `MuseScore
4.x`, retaining the single two-staff `keyboard.piano` accompaniment
          via `harness/corpora.py:extract_piano`.
        - **PDMX filtered piano subset** (source finding: Zenodo record
          `15571083`, DOI `10.5281/zenodo.15571083`, deposit metadata
          `CC-BY-4.0`, `pnlong/PDMX@7abbd6d9` `wrangling/pdmx.py#L175-L287` and
          `wrangling/full.py#L52-L58`), staged at `DOWNLOADS/PDMX.csv` and
          `DOWNLOADS/mxl.tar.gz`. Retained only when
          `subset:no_license_conflict == True`, `subset:all_valid == True`,
          `license_url` is in `PDMX_LICENSES` (`CC0-1.0` or Public Domain Mark
          `1.0`), `n_tracks == 1`, de-duplicated (`subset:deduplicated == True`
          when column present, plus exact canonical `Text Score 2` `SHA-256`
          deduplication), non-empty (`>= 8` measures, `0` all-rest pieces), and
          passing the two-staff piano screen. Because `subset:no_license_conflict`
          is an uploader-assertion + metadata-copyright screen rather than a
          judicial rights determination, per-score `license_url` and source IDs
          are preserved in `omr-synth-manifest-v1`.
    - **`nc_sa` (optional segregated bucket):** permitted only for upstream
      repositories whose pinned commit carries an explicit `CC BY-NC-SA 4.0`
      license file verified before fetch (source findings:
      `DCMLab/mozart_piano_sonatas@5337257a5318711e6302cfe85c3f1a6ade3c6271`
      `LICENSE#L1-L3`,
      `DCMLab/beethoven_piano_sonatas@ea7181bff88abc8713257234f7ec4033178c57a9`
      `LICENSE#L1-L3`,
      `fosfrancesco/asap-dataset@afc815c75c42e83a79c03feb6da8a35e77d4c6b8`
      `LICENSE.md#L1-L3`,
      `craigsapp/mozart-piano-sonatas@0f1f49d914494f8461709b2a2642153bb240c6da`
      `LICENSE.txt#L1-L9`,
      `craigsapp/haydn-piano-sonatas@299abc8f11eed4982f9fcddf2fc519b7b50b6214`
      `LICENSE.txt#L1-L9`, and
      `craigsapp/scarlatti-keyboard-sonatas@567731b13020802a422bd5aa49347ee3dac3ea25`
      `LICENSE.txt#L1-L10`). Repositories lacking a repository-level reuse
      license in their git tree (source findings: inspected trees
      `craigsapp/beethoven-piano-sonatas@2d6627b8a2b085145b2be48e640fbb993771542b`
      and `craigsapp/chopin-mazurkas@fc3a8fb6cba7fdad2183fee67853789bbfadb3a0`
      contain no `LICENSE*` file) are classified `rights_unverified` and
      rejected fail-closed.
    - **`private_traindev` (optional local-only bucket):** restricted to the
      `16` accepted non-test `TRAIN_DEV` pieces from `gold-cache` (`gold-07`
      through `gold-17` and `gold-19` through `gold-23`), never mixed into
      `permissive` or `nc_sa` manifests.
2. **Forbidden label sources:** public image-plus-partial-label datasets
   (`GrandStaff`, `Camera-GrandStaff`, `FP-GrandStaff`, `OLiMPiC`,
   `Polish-scores`, `SMB`) are never ingested into any W4 manifest.
3. **Fail-closed `TEST` exclusion (`OMR-REQ-021`):** during local intake setup
   (strictly within the Delivery Wave's digest-and-work-identity scope and
   without parsing `TEST` gold notation), the intake gate verifies
   `test-exclusion.json` (`SHA-256`
   `65a798c51095c8cd6f37374428e6e9a39cba7954d33fe047b49959f87538a80b`), the raw
   byte `SHA-256` digests of the `7` staged `TEST` files in `gold-cache`
   (`gold-01` through `gold-06` and `gold-18`), and the normalized
   `(composer_surname, work_title_tokens, catalogue_or_opus)` work identities
   from authorized non-notation batch/archive metadata (`--gold-status` and
   private-archive metadata). During intake filtering, an individual candidate
   is **rejected from admission and counted** if:
    - its work-identity metadata (composer and work title in `PDMX.csv` /
      Lieder header / MusicXML `<work>` or `<movement-title>` / `<creator>`) is
      missing, blank or generic placeholder text (`Untitled`, `Piano Solo`,
      numeric-only) (`excluded_missing_metadata`);
    - its raw file `SHA-256`, extracted MusicXML `SHA-256`, or batch ID matches
      any `TEST` digest or batch entry (`excluded_test_match`); or
    - its normalized composer + work/catalogue tokens match any of the `7`
      `TEST` works (`excluded_test_match`).
      Separately, the run **aborts immediately** if `test-exclusion.json`, raw
      `TEST` file digests or the `7` non-notation `TEST` work-identity records
      cannot be loaded and verified before intake begins, or if the post-intake
      manifest audit detects **any** `TEST`-matching entry inside an admitted
      manifest (`> 0` post-admission leak). Public reports emit only aggregate
      `excluded_missing_metadata` and `excluded_test_match` counts (`OMR-REQ-015`).
4. **Canonical normalization and coverage accounting:** every retained score
   must pass `harness/screen.py` structural screening, `from_musicxml(X) ->
v2_canon -> to_musicxml(v2_canon) -> X_canon`, and `music21.converter.parse`
   without error, recording per-measure category densities (`N1`–`N8`, `L1`–`L5`,
   `D2`–`D4`, `D7`, `P2`–`P3`, `X1`, voice multiplicity) and shortfalls against
   W3 `TRAIN_DEV` reference rates.

## W4b: Seeded annotation injection and unlabeled clutter policy

1. **Gap-driven seeded injection (`OMR-REQ-022`):** given canonical `v2_canon`
   (or `X_canon`) and deterministic sample seed `SHA-256(run_seed || source_id
|| variant_idx)`, the injector samples target per-piece densities spanning
   the real books' multi-modal distributions (`0x` sparse through classical
   dense) and injects only the positive shortfall above the piece's native rate:
    - **`N6` fingering:** digits `1`–`5` (`1` digit per chord notehead, stacked,
      never duplicating an existing fingering on the same pitch, skipping rests
      and tied-continuation notes), piece-level density mixture (`25%`
      fingering-free `0.0/m`, `50%` moderate `1.5–3.5/m`, `25%` dense
      `5.0–8.5/m`), default treble-above / bass-below with sampled flips;
    - **`N1` dynamics and `N2` hairpins:** `Text Score 2`-supported dynamic
      marks and non-overlapping same-staff wedges anchored to valid beat/note
      onsets, including coupled dynamic-plus-hairpin pairs;
    - **`N3` expression text and `N4` tempo text:** sampled from the supported
      `Text Score 2` Italian/English performance vocabulary at measure/phrase
      boundaries;
    - **`N5` pedal:** both `line` (bracket) and `pedstar` (`Ped.` + `*`) styles
      on bass-staff harmonic spans (`1` beat to `2` measures, clean re-pedaling
      at barlines/chords);
    - **`L2` slurs, `L3` articulations/fermatas, `L4` arpeggios and `P3`
      ottavas:** valid note-to-note slurs (including overlapping, explicit-side
      and cross-staff slurs), staccato/accent/tenuto/fermata tokens, multi-note
      chord arpeggios, and high/low ledger-passage `8va`/`8vb` spans;
    - **Source oversampling weights:** weight candidate sampling toward pieces
      containing `D2` tuplets, `D4` cross-staff events, `P2` mid-piece clef
      changes and `N8` repeat/volta barlines so batch rates meet or exceed
      `TRAIN_DEV` reference rates.
2. **Validation and injection log:** every injected score `v2_inj` must pass
   `validate_document` (`0` diagnostics, `0` review markers) and `to_musicxml`
   to `X_inj`, writing a structured `injection-log.json` listing exact counts
   injected per category and measure.
3. **Unlabeled clutter invariant:** non-notation distractors (faint graphite
   pencil strokes, handwritten `1`–`5` digits near or away from printed notes,
   mirrored backside show-through and inner-margin gutter shading) are applied
   exclusively in W4d on rasterized page PNGs **after** W4c label derivation.
   Automated scenario tests verify that `v2` labels with clutter enabled vs.
   disabled under the same layout seed are byte-identical.

## W4c: Dual-engine rendering, layout matching and round-trip gates

1. **Layout-density and style sampling (`G1`–`G7` coverage):** before rendering
   each score, sample target `measures_per_system` (spanning `2` to `7+`,
   centered around `4.3–4.7`) and `systems_per_page` (`3` to `6`, spanning `9.5`
   to `48` measures/page across plate groups `G1`–`G7`), encoding explicit
   `<print new-system="yes"/>` / `<print new-page="yes"/>` breaks when using
   encoded-break mode (or sampling spacing/scale parameters in auto-break mode)
   and sampling music fonts (`Leland`, `Bravura`, `Gootville`, `Petaluma`, plus
   MuseScore's `Finale Maestro` / `Finale Broadway` and Verovio's `Leipzig`) and
   line widths (`staffLineWidth`, `stemWidth`, `barLineWidth`), while keeping
   Verovio `pedalStyle="auto"` so per-mark `line` versus `pedstar` pedal forms
   encoded in `X_inj` are never overridden at render time
   (`src/pedal.cpp#L93-L106`).
2. **Engine A — Host `MuseScore 4.x` driver, ordinal reconciliation and gate:**
    - Invokes `MuseScore4.exe -j job.json -S style.mss -r 300` (never `-T`),
      requesting `["score.png", "score.musicxml", "score.mpos", "score.spos"]`.
    - Rejects any score with collapsed multimeasure rests and enforces **two
      separate fail-closed structural checks**: (a) an exact `1:1` bijection
      between `.mpos` `<element>` IDs (`0..M-1`) and canonical `MeasureBlock`
      ordinals (`1..M`), and (b) exact equality of `(page, system ->
[first_ordinal, last_ordinal])` spans between `.mpos` `(page, y)` measure
      groups and `harness/systems.py:system_starts(R_ms.musicxml)`.
    - Maps `.mpos` `0`-based `page` to `score-{page + 1}.png`, converts
      `x, y, sx, sy` to untrimmed `300 dpi` PNG pixels by dividing by `12.0`,
      and expands each system box (and each measure box's `[y0, y1]` over its
      horizontal `[x0, x1]` barline span) vertically up to the mid-gap boundary
      with adjacent systems so all rendered ledger lines, pedals, dynamics,
      fingerings and ottavas assigned to that system/measure are enclosed (`0`
      ink-clipping check).
    - **Round-trip label gate:** runs `compare_file(R_ms.musicxml, X_inj)` (all
      19 W1 content categories + supplementary checks) and `musicdiff 6.0`
      detail comparison. Any piece with a counted content difference in a
      target category is **dropped** and logged by category; passing re-exports
      are converted via `from_musicxml(R_ms.musicxml)` and sliced per verified
      system via `split_score`, confirming `0` differences on `assemble`
      round-trip.
3. **Engine B — Isolated `Verovio 6.x` driver, ordinal reconciliation and gate:**
    - Runs offline in `DOWNLOADS/w4-synth-venv`: loads `X_inj` into
      `verovio.toolkit()` with `svgBoundingBoxes=True` and `svgViewBox=True`,
      renders pages `1..getPageCount()` via `renderToSVG(p)` and rasterizes
      each SVG to an untrimmed `~300 dpi` PNG.
    - Applies the full cumulative SVG affine transform (including
      `definition-scale` `viewBox` scaling and `page-margin` translation,
      `src/svgdevicecontext.cpp#L550-L577`) to extract `<g class="system">` and
      `<g class="measure">` pixel bounding boxes (checked on synthetic
      calibration fixtures to match rasterized ink within `<= 2.0 px`, with
      both system and measure vertical bounds expanded up to the mid-gap
      boundary to enclose all system-owned notation ink), and verifies an exact
      **`1:1` measure-count and order match** between the ordered SVG `<g
class="measure">` elements across pages and the canonical `MeasureBlock`
      ordinals (`1..M`) of `X_inj` (dropping any mismatch fail-closed).
    - **Fail-closed round-trip label gate:** exports `R_vrv.mei = tk.getMEI()`,
      parses both `X_inj` and `R_vrv.mei` (`format="mei"`) in `music21 10.5.2`,
      and pairs `musicdiff 6.0` with **direct `R_vrv.mei` XML supplementary
      checks** comparing expected values, staff/measure attachments and counts
      against `X_inj` for the target facets that `musicdiff 6.0` does not
      establish (`fingering` MEI fingering elements, `cross_staff` `@staff`,
      `voice` multiplicity/order, effective `pedal` style resolving `<pedal
@form>` with fallback to `scoreDef/@pedal.style` and default sign
      `Ped.`/`*` under `pedalStyle="auto"`, checked in `setup-w4-w5` / preflight
      on a single rendered fixture containing both `line` and `pedstar` styles,
      `ottava` `<octave>`, `arpeggio` `<arpeg>`, `slur` `<slur>`, `hairpin`
      `<hairpin>` and `dynamics` `<dynam>`), while **excluding before `verovio` emission any
      score containing an applicable W1
      [supplementary-check facet](comparison-protocol.md#supplementary-checks)
      (such as extended-trill `wavy-line` spans, text-extension `dashes`,
      voice-leading `bracket` lines, parenthesized
      noteheads/accidentals/metronomes, `other-dynamics` text, tremolo stroke
      counts, `discontinue` pedal-line ends or beam-hook directions) unless an
      equivalent fixture-tested MEI check is enabled** (routing those scores to
      `MuseScore 4.x`, where `compare_file` checks all W1 supplementary facets).
      Any sample with a non-zero difference in either
      `musicdiff` or the MEI supplementary checks is **dropped fail-closed**
      (painted SVG child paths/glyphs may be recorded as diagnostic telemetry
      only, never waiving a failed check). If a category's gate drop rate on
      `verovio` exceeds `5%`, that category is disabled for `verovio` and
      **any score containing native or injected marks of a disabled category is
      excluded from `verovio` emission** so `verovio` labels never carry
      unverified marks. For passing samples, Verovio's verified `1:1` SVG
      system/page break ordinals are written as `<print>` breaks onto `X_inj`
      (`X_inj_vrv_breaks`), converted via `from_musicxml(X_inj_vrv_breaks)`,
      sliced via `split_score`, and verified via `assemble` (`0` differences).
4. **Stage S3 round-trip exit check and symbolic-gate scope (`OMR-REQ-014`):**
   evaluates `>= 50` distinct injected scores on `MuseScore 4.x` and `>= 50` on
   `Verovio 6.x`, reporting exact pass/drop counts and per-category survival
   rates per engine. The re-export and `Text Score 2` round-trip gates verify
   symbolic preservation of the checked facets; the renderer is trusted to paint
   them, and the gates do not verify each mark's presence or legibility in the
   PNG. Where recorded, Verovio checks for non-empty painted SVG paths or glyphs
   establish element presence in the SVG only; they are diagnostic, do not waive
   a failed symbolic gate, and establish neither PNG-pixel fidelity nor
   recognizer accuracy.

## W4d: Tier R degradation, co-warped crops, YOLO boxes and statistics

1. **`Tier R` restored-facsimile residue chain (`OMR-REQ-024`):** seeded
   page-level transform modeling residual artifacts observed on restored
   US-Letter facsimile PDFs:
    - smooth low-frequency 2D displacement field `(dx(x, y), dy(x, y))`
      (horizontal staff-line wave/bow `<= 0.35%` of page height and mild skew
      `<= 0.4 deg`);
    - optical/resampling point-spread blur (`sigma` `0.4–1.0 px`) plus mild
      unsharp/deblur ringing;
    - low-frequency illumination gradient, warm/neutral paper tint, sensor/JPEG
      compression residue (`quality` `78–95`), faint horizontally mirrored
      next-page show-through (`alpha` `0.02–0.06`), and spine/gutter edge
      shading;
    - unlabeled clutter policy from W4b (faint graphite pencil curves and
      handwritten digits on a sampled subset of pages).
      (Optional lightweight `Tier P` perspective/curl hooks may be exercised in
      unit/scenario tests, while bulk `Tier P` corpus generation remains deferred
      per the Wave entry.)
2. **Exact box co-warping and `14.0 px` system cropping:**
    - Dense boundary sample points `(x_i, y_i)` along each clean system and
      measure rectangle (expanded vertically to include ink/annotations halfway
      toward neighboring systems, matching W3's crop-margin rule) are mapped
      through the exact forward displacement field to `(x'_i, y'_i)` and bounded
      to clipped page coordinates, emitting standard normalized YOLO rows
      `class_id cx cy w h` (`0 = grand_staff_system`, `1 = measure`).
    - On `>= 50` degraded pages per engine, an automated geometric + ink-containment
      overlay check verifies `0` missed or merged systems and renders contact
      sheets for audit.
    - Each warped system box is cropped and rescaled by `14.0 / local_staff_space_px`
      to `14.0 px` per staff space (also verifying clean rescaling hooks at
      `10.0 px` and `20.0 px`), stored alongside its canonical per-system
      `Text Score 2` slice, `carry_in` header and `omr-synth-manifest-v1`
      provenance row (`sample_id`, `seed`, `source_id`, `rights_variant`,
      `engine`, `degradation_tier`, `crop_sha256`, `label_sha256`).
3. **Throughput and sim-to-real statistics (`>= 100` pages per engine):**
    - Records wall-clock `seconds/page`, worker count, peak RSS (`MiB`) and
      `bytes/page` (page PNG + crops + labels) over `>= 100` rendered/degraded
      pages on `MuseScore 4.x` and `>= 100` pages on `Verovio 6.x`.
    - Computes six objective image descriptors on both the synthetic `Tier R`
      `14.0 px` crops and W3's `323` `TRAIN_DEV` real `14.0 px` crops (`0`
      `TEST` reads): (1) measured staff-space (`px`), (2) staff-line vertical
      run thickness (`px`), (3) Laplacian variance blur index, (4) paper
      background `sigma` noise, (5) `p95 - p05` foreground/background contrast,
      and (6) residual staff-line vertical slope/bow (`px` peak-to-peak),
      reporting `p05 / median / p95` and checking whether each real `TRAIN_DEV`
      median falls inside the synthetic `5th–95th` percentile interval.

## W5: Blind system-detection benchmark and candidate assembly validator

1. **Candidate blind detectors (`OMR-REQ-025`):** each trusted local detector
   worker is supplied **only** a raw `2300 x 3185` restored facsimile page PNG
   (`K_page`, `box-overrides.json`, source maps and MusicXML are not supplied to
   the detector call; `close_fds=True`, no filesystem chroot claimed) and emits
   predicted system boxes `[(x0, y0, x1, y1, detected_staff_count), ...]`:
    - **`comb_dp_blind` (in-repository automatic baseline):** thin horizontal
      5-line staff comb + dynamic programming without `K_page` or manual
      overrides, pairing consecutive staves into grand-staff systems using
      left-edge system-barline/brace vertical ink connectivity and inter-staff
      gap ratios (`alignment.py`'s `K_page`-guided no-override mode may be
      reported alongside purely as an oracle-count ablation, clearly labeled
      non-blind);
    - **`copisteria_front` (`kobimusic/copisteria@2be4a9d8`, `Apache-2.0`):**
      runs `copisteria` layout extraction in `DOWNLOADS/w2-copista-venv`,
      emitting one box per `Layout.systems` entry spanning its member
      `Layout.staves` (`detected_staff_count = len(sy.staves)`);
    - **`homr_cli` (`liebharc/homr@0.7.1`, `AGPL-3.0`, offline external CLI
      only):** invokes `homr <scratch_page.png> --write-staff-positions`
      offline inside `DOWNLOADS/w5-homr-venv` on an ephemeral scratch PNG whose
      entire directory is removed in `finally`. Because HOMR flattens
      `MultiStaff` groups without group IDs and normalizes `<stem>.txt`
      coordinates (`class cx cy w h`) to its border-autocropped/resized canvas
      (`homr/main.py#L116-L146`, `homr/staff_position_save_load.py#L16-L42`),
      `homr_cli` boxes are scored **if and only if** the adapter establishes a
      fixture-validated exact inverse transform back to the `2300 x 3185` page
      frame (for example, proving zero border autocrop occurred on pages with
      white outer margins or recovering exact crop bounds verified within
      `<= 2.0 px` on synthetic full-page calibration fixtures) and explicit
      grand-staff (`class == 1`) / paired single-staff (`class == 0`) grouping;
      on any page or run where exact page-frame registration cannot be verified,
      `homr_cli` is reported transparently as `unscorable_page_frame` with exact
      affected page counts rather than fabricating FP/FN or recall numbers.
2. **Matching geometry and failure taxonomy against W3 oracle boxes:** given
   `G` W3-approved grand-staff boxes (`g_1..g_G`, total `N_gold` across the
   evaluated split) and `P` predicted boxes (`p_1..p_P`, total `N_pred`) on a
   page:
    - define oracle-width coverage
      `h_cov_gold(p, g) = max(0, min(p.x1, g.x1) - max(p.x0, g.x0)) / max(1, g.w)`,
      min-width containment
      `h_contain(p, g) = max(0, min(p.x1, g.x1) - max(p.x0, g.x0)) / max(1, min(p.w, g.w))`,
      oracle-height coverage
      `v_cov_gold(p, g) = max(0, min(p.y1, g.y1) - max(p.y0, g.y0)) / max(1, g.h)`,
      and min-height containment
      `v_contain(p, g) = max(0, min(p.y1, g.y1) - max(p.y0, g.y0)) / max(1, min(p.h, g.h))`;
    - `p` **fully covers** `g` when `IoU(p, g) >= 0.50`,
      `h_cov_gold(p, g) >= 0.85`, and `v_cov_gold(p, g) >= 0.70` (ensuring an
      isolated half-width, full-height two-staff prediction has
      `h_cov_gold = 0.50 < 0.85` and classifies as `split_or_truncated_gold`,
      never `exact_two_staff_match`, as required by a regression test fixture);
    - `p` **associates** with `g` (capturing both full matches and partial-staff
      or horizontally/vertically truncated boxes) when `p` fully covers `g` or
      (`h_contain(p, g) >= 0.60` and `v_contain(p, g) >= 0.60`);
    - **Mutually exclusive `N_gold` oracle partition (evaluated in strict
      precedence order so counts sum to `N_gold`):**
        1. **`missed_gold` (`FN`):** `g` has `0` associated predictions;
        2. **`merged_gold`:** at least one prediction associated with `g` also
           associates with another distinct oracle box `g' != g` (prediction-side
           `merged_preds / max(1, N_pred)` is reported alongside: predictions
           associating with `>= 2` distinct oracle boxes; note that Stage S0's
           runtime observation in
           [#1489 comment 7108805391](https://github.com/hcoona/three/issues/1489#issuecomment-7108805391)
           of `32 / 92` `copista-28m` pages having `>= 3` staves in a MusicXML
           part was a MusicXML failure count, distinct from this W5 geometric
           merge predicate);
        3. **`split_or_truncated_gold`:** `g` is not `merged_gold`, and either
           `>= 2` predictions associate with `g` (e.g., separate treble and bass
           1-staff boxes) or `g`'s sole associated prediction does **not**
           `fully cover` `g` (catching horizontally or vertically truncated
           partial-only boxes);
        4. **`exact_two_staff_match`:** `g`'s sole associated prediction `p`
           associates with no other oracle box, `fully covers` `g`, and has
           `detected_staff_count == 2`;
        5. **`exact_wrong_staff_count`:** same 1-to-1 full coverage as (4), but
           `detected_staff_count != 2`;
    - **Spurious false positive (`FP`, denominator `max(1, N_pred)`):**
      prediction `p` associates with `0` oracle boxes;
    - **Ink-clipping check (denominator `N_matched` = `exact_two_staff_match +
exact_wrong_staff_count`):** a 1-to-1 matched prediction clips ink if `p`
      excludes dark notation pixels inside the eroded interior (`inset 4 px`) of
      the approved W3 oracle box `g` beyond peripheral page noise (`> 0.1%` of
      `g`'s foreground ink pixels).
3. **`TRAIN_DEV` development vs. single locked `92`-page report (bound to
   accepted W3 snapshot digests):**
    - Before running any formal W5 benchmark, preflight verifies the staged W3
      snapshot against the accepted `w2-s0-formal-3` digests recorded in
      [#1490 comment 7108804779](https://github.com/hcoona/three/issues/1490#issuecomment-7108804779)
      (`pages_sha256`
      `8698d6cc4ad52b28ccb49d55442142a5cb6488a867be69e8c3457985cd3d0b83`,
      `geometry_sha256`
      `8a7dfe0ec37546c8f9347872dec946aa0c840aee36301f41eaa1ae835969e84e`,
      `overlays_sha256`
      `69a671f815ddc07470edefab97e61e247d8967ecd8783cedcc9f124835623c90`, and
      `test_exclusion_sha256`
      `65a798c51095c8cd6f37374428e6e9a39cba7954d33fe047b49959f87538a80b`),
      aborting fail-closed on any mismatch and retaining the sanitized input
      attestation in `RUN/report/`.
    - All detector development, bug fixes and pairing-threshold selection happen
      exclusively on the `69` `TRAIN_DEV` pages (`323` oracle systems; `0`
      `TEST` reads).
    - Once frozen on clean `origin/main`, at most **one** completed zero-tuning
      `92`-page geometry evaluation (`69` `TRAIN_DEV` + `23` `TEST` pages = `434`
      oracle boxes, reporting `TRAIN_DEV`, `TEST` and per-book-group `G1`–`G7`
      tables separately) may run. That pass reads **only** page PNGs and
      `alignment-manifest.json` box coordinates — it never reads `TEST` MusicXML
      or `Text Score 2` notation labels and does not consume W2 recognizer
      `TEST` touches.
    - **Train-vs-no-train decision rule (evaluated strictly on `TRAIN_DEV`,
      `N_gold = 323`):** if at least one Apache/MIT/in-repo blind detector
      achieves `exact_two_staff_match / N_gold >= 98.0%`,
      `merged_preds / max(1, N_pred) <= 1.0%`,
      `merged_gold / N_gold <= 1.0%`,
      `split_or_truncated_gold / N_gold <= 1.0%`,
      `FP / max(1, N_pred) <= 1.0%`, and **`0 / N_matched` ink-clipped matched
      crops**, W5 recommends using that deterministic detector without training
      a neural detector; otherwise W5 recommends training a lightweight YOLO
      system detector in the next GPU Wave using W4's co-warped YOLO page
      labels.
4. **Candidate carry-state system-assembly and integrity validator:**
    - Given predicted per-system `Text Score 2` documents and the expected
      ordered `[(page_1, system_1), ..., (page_K, system_K)]` sequence for a
      piece, the validator performs deterministic fail-closed checks without
      inventing or silently repairing musical events: 1. parses each system document (`parse_document` + `validate_document`),
      verifying that the ordered list of `(doc.page, doc.system)` tuples
      equals the expected sequence exactly before assembly; 2. delegates whole-piece assembly, carry-in/carry-out link verification,
      split-measure joining, spanner closure and assembled-score semantic
      validation directly to `sheet_music_omr.assembly.assemble` (flagging
      `AssemblyStatus.NEEDS_PERSON` on review markers or `<trill)>` and
      `AssemblyStatus.FAILED` on any diagnostic); 3. on `AssemblyStatus.SUCCESS`, runs forward `to_musicxml` conversion
      and `music21.converter.parse`, emitting structured per-piece/system
      diagnostic records (`omr-assembly-validation-v1`) supporting W2 gate
      `G3 >= 99%`.
    - **Required oracle test expectation:** automated tests on repository
      fixtures (and local verification on W3's `TRAIN_DEV` slices) must observe
      `100%` pass and `0` round-trip differences on valid system slices and
      deterministic `FAILED` / `NEEDS_PERSON` rejection on injected
      missing-system, wrong-`(page, system)`-tuple, measure-gap, unclosed-spanner
      and carry-mismatch faults.

## Finite execution bounds, ledgers, stops, privacy and cleanup

- **Accident-fuse safeguards and retired `PR #1752` campaign authorization
  (`ledgers.py` and `cli.py` enforce the download, disk and per-run checks on
  the supplied `DOWNLOADS` / `RUNS` roots and enforce
  `DOWNLOADS/w4-w5-run-ledger.jsonl` on `--formal` runs, including `--mode
locked92` which requires `--formal`; the `PR #1752` Wave execution grant ended
  on closure, so any new external download, batch synthetic generation, detector
  training or private-page execution requires a new accepted Delivery Wave
  entry, any future authorized formal run must reuse or carry forward the
  preserved `w4-w5-download-ledger.json` and `w4-w5-run-ledger.jsonl` rather
  than an empty `DOWNLOADS` root — which never resets spent counts or the
  completed `locked92` pass — and any rerun of the locked `92`-page W5
  box-geometry report also requires an accepted protocol amendment):**
    1. **Download ledger (`DOWNLOADS/w4-w5-download-ledger.json`):** under an
       exclusive lock, meters every HTTP `HEAD`/`GET` metadata probe and
       reserves exact byte budgets before starting any wheel, checkpoint or
       optional `nc_sa` archive transfer (reconciling actual transferred bytes
       on completion or failure, retaining failed/aborted or crashed uncertain
       reservations conservatively, reusing verified cached files at `0` new
       bytes, and failing closed if any tool attempts an unmetered transfer),
       stopping before cumulative W4/W5 downloads exceed **`15,000,000,000`
       bytes (`15 GB`)** (`PR #1752` campaign closed at `341,067,483` recorded
       bytes across `204` settled entries; positive download authorization does
       not carry forward without a new accepted Delivery Wave bound). Historical
       `download-ledger.json` and `w2-download-ledger.json` remain untouched.
    2. **Generated disk cap:** all local W4/W5 proof output directories reside
       under a metered W4/W5 output root (`RUNS/w4-w5-*`), stopping and
       returning to the repository owner before combined generated local W4/W5
       proof outputs exceed **`50,000,000,000` bytes (`50 GB`)** on disk
       (`PR #1752` campaign closed at `889,390,301` bytes across
       `w4-w5-formal-1`, `w4-w5-formal-2`, `w4-w5-formal-w5-traindev` and
       `w4-w5-formal-w5-locked92`).
    3. **Per-run and per-worker bounds:** at most **`5,000` rendered pages** in
       any single proof run and **`300` seconds** per batch worker invocation.
    4. **Persistent formal-run ledger (`DOWNLOADS/w4-w5-run-ledger.jsonl`):**
       under an exclusive lock (`.w4-w5-run-ledger.lock`), atomically reserves
       the run's planned page count and start slot **before** any formal Stage
       S3 or W5 private-page work begins (recording UTC timestamp, `git commit`,
       clean-tree check, command, `reserved_pages` and `status: "started"`), and
       appends a settlement record (`actual_pages`, `status: "completed" |
"failed"`) on exit; an unsettled `"started"` record from a hard crash
       charges its full `reserved_pages` and blocks further formal starts until
       inspected, and output cleanup never deletes, edits or resets the ledger.
       Reaching **any** download, disk, per-run or formal-ledger ceiling below
       **stops execution before exceeding the bound and routes any request to
       raise or amend a ceiling to the repository owner** via `#1491`, `#1497`
       or `#686` under an accepted Delivery Wave:
        - **`25,000` cumulative pages** across all formal Stage S3 and W5 runs
          combined (charging `actual_pages` on settled runs and `reserved_pages`
          on unsettled crashes; `1,215` settled pages recorded at `PR #1752`
          closure);
        - **`20` formal `69`-page `TRAIN_DEV` W5 detector benchmark starts**
          (`1 / 20` starts recorded on `w4-w5-formal-w5-traindev`); or
        - **`3` starts toward the single locked zero-tuning `92`-page W5
          box-geometry count report**, with a hard stop prohibiting any further
          `92`-page start once **one** `92`-page pass settles with
          `status == "completed"` (**spent and locked** at `1 / 3` starts and
          `1 / 1` completed pass on `w4-w5-formal-w5-locked92`).
          Routine local unit/scenario tests (`pytest`) and repository-fixture
          checks without network fetches or private-data access remain
          unconstrained.
- **Stop conditions and cleanup:** inside `unshare -rn --pid --fork
--kill-child=SIGKILL`, `timeout -s KILL` runs as namespace PID `1` while the
  outer `unshare` wrapper is kept alive to reap PID `1`; the parent supervisor's
  `finally` block deletes each private-page scratch directory (including any
  temporary `homr` PNG, `<stem>.musicxml` and `<stem>_teaser.png`) only after
  `unshare` has exited with `proc.returncode >= 0` (confirming `unshare` reaped
  PID `1`), retaining the scratch directory untouched and aborting fail-closed
  if `unshare` does not exit within `5.0 s`, was killed by a signal
  (`proc.returncode < 0`), or directory removal fails. Any clean-tree failure on
  `--formal`, unverified process-tree network isolation before private-input
  exposure, unreconciled ledger state, failed W4a `TEST`-exclusion
  verification, **post-admission** `TEST` overlap inside an admitted manifest,
  MuseScore preference drift, coordinate-scale sanity failure, bound exhaustion
  or [OMR-REQ-015](requirements.md#omr-req-015-privacy-and-fixture-provenance)
  privacy-scan hit aborts immediately with non-zero exit status, preserves
  append-only ledgers and sanitized local diagnostics for inspection, and writes
  no unsanitized report.

## Offline piano exercise check

**Question for [#2283](https://github.com/hcoona/three/issues/2283).**
Can both sides of a change in a second voice reach a reader as distinct
crops with the relevant ink still present? Test this on programmatically
written **development** exercises. Require the applicable
[Delivery Wave](../../../../../docs/delivery-wave.md) entry and this procedure,
independently reviewed and accepted on `main`, before implementation or
execution. This is a separate local check, not W4/W5 execution, W9c
admission, training or the
[independent study](recognition-design.md#test-on-new-music-without-giving-up-known-answers).
Never promote any of these examples to unseen music.

### Fix the exercise and the denominator

Use three original two-staff backgrounds in 2/4, each with twelve written
bars on one page and system starts at 1, 5 and 9. Vary the moving line's
rhythm and contour across backgrounds. Keep a shared-stem two-note chord
in bar 1. Use the treble at the first break, treble at the second break
and bass at the first break, respectively, for the added part. Cross the
following choices within each background:

- In the bars on either side of the chosen break, add an independent
  half note in neither bar, just the earlier, just the later, or both.
  For both, write the same pitch twice, either struck twice or tied.
  Keep the moving line. No added line does not mean a printed rest.
- On the other staff, independently switch between a tie and a repeated
  attack across the other break and between two quarters in bar 7.

This gives `3 × 5 × 2 × 2 = 60` planned pages and `180` system positions.
Compare only one change at a time, holding the other choices fixed:
48 single-note additions along the four edges of the untied presence
square, 12 ties on the added line, 30 ties across the other break and
30 within-bar ties. Keep all 120 pairs. Neither a missing head nor a
missing crop is an untied control. These are repeated conditions, not
independent works. No substitution, layout search or detector tuning.

### Freeze and check the evidence

1. Before drawing, freeze the generator and independent expected event
   table, cases, order, pitch and rhythm rules, anonymous page keys,
   controls, checks and intended edits. Use no external music. Require
   valid Text Score 2, canonical MusicXML round trip and exact assembly at
   the actual breaks. Independently reconstruct both staves' clocks from
   the XML, including chord members, voice, duration and both printed and
   playback tie ends. Check the directed pairs, attack changes, carry and
   unchanged neighbors. Allow only reversible layout and ID annotations
   on the engraving copy. Do not derive the answer from the export.
2. Use installed Verovio 6.4.1 with Bravura, encoded breaks, XML ID seed
   123, scale 100, staff and system spacing 12, no header or footer, fixed
   1340 by 1900 viewport. Rasterize that SVG on white at the same size
   with CairoSVG 2.9.1 and Pillow 13.0.0. This is one clean diagnostic
   view, not a substitute for either W9c renderer or registered scans.
   Check the native MEI against the labeled input with the project's
   musicdiff and supplementary checks. Reconcile actual bars, layers,
   staff lines, head positions, stems, chord membership and tie endpoints
   with that edition. Apply the [paper rules](text-format.md#transcription-rules)
   independently of the encoded IDs: use rhythmic overlap, shared stems
   and stem direction for voices. Use actual head extents and centers,
   vertical placement and staff edges to assign arc ends. Check both
   head ends within a system. Across systems require four contacts:
   source head to the staff end, then the continuation edge after the
   opening signs to the target head. Keep an unresolved outgoing arc
   distinct from a tie established across the break. Neither MEI identity
   nor successful assembly proves printed attachment.
3. Give the unchanged [W8 blind extraction](../src/sheet_music_omr/training/w8_runner.py)
   only opaque keys, page numbers and original PNGs in a separate process.
   No source, reference geometry, controls or expected system count.
   Freeze all returns, including empty lists, before joining by actual
   staff coordinates. Require each returned box to contain the full
   ten-line extent of exactly one system and no staff from another,
   in order, with no missing or extra boxes. Count omissions, duplicates,
   merges, splits, clipping and unknowns. Never supply an answer box.
4. Verify a no-op redraw pixel for pixel. On copies of the same SVG tree
   suppress only the intended cue, without reflow. Check each added head
   and stem, both members and the common stem of the guard chord, both
   heads of every tied or repeated pair and each arc fragment separately.
   On the page and after resampling require at least four distinct pixels
   darkened by at least 64 on the 0–255 scale per head or stem and in
   each horizontal third of each fragment. Use the full original arc
   extent to set the thirds. This measures local signal only.
5. Before drawing, fix how to locate required regions and test for the
   same local pattern on **both** sides. Locate each side from its own
   staff, bars, neighboring events and expected pitch, not the other
   image's absolute coordinates. Require surrounding notes, no replacement
   rest or extra voice in an absent slot, and both correct heads without
   a joining arc for a reattack. If neighboring ink also satisfies the
   positive test there, or attachment or absence is uncertain, hold the
   pair. Count changes elsewhere separately; do not attribute them to
   a single glyph.
6. Repeat the local checks through the original floor/ceiling crop and
   actual bicubic resize, never a new detection. First reproduce all
   returned grayscale bytes exactly. Map the complete required regions,
   including negative search areas and all endpoints, through both stages.
   Each must survive in its own unique system crop. Loss of any target
   foreground, clipped regions or ambiguous ownership preclude complete
   support even if the remaining pixels pass. Record other clipping.
7. Exercise intact and absent controls and deliberate wrong-member,
   wrong-staff, missing-fragment, clipped, substituted and incomplete
   cases. Reject a misplaced edge end with correct IDs and arc body,
   a local mimic in a negative control, a cropped-away negative region
   with its neighbors intact and a cut tip above the signal threshold.
   Include two different answers with identical observed crops.
   Require the intended decisions before relying on the check. Compare
   ordered crop dimensions and bytes, retaining multiplicity and empty
   cases. Check count and dimension shortcuts separately. Report page
   and crop support by condition and both sides of each edit. A pair
   needs both complete pages, all local positive and negative checks,
   intact protections and distinct returned evidence. Differences in size
   or unrelated pixels cannot rescue failed local checks. Report partial
   evidence without upgrading the pair. Only all planned pairs support
   a complete panel; otherwise identify the first failing stage and keep
   the full denominator.
   Even complete support does not establish legibility, effective loss,
   recognition accuracy or transfer.

### Run locally and stop safely

Use only the owner's offline CPU and existing tools. Bind the clean
accepted project source, dependency lock, local scripts, interpreters,
libraries, renderer resources, fonts, options and inputs by digest before
use and verify them afterwards. Use a fresh private directory outside all
worktrees with no symlink traversal. Isolate each worker with a clean
environment, no credentials, loopback only, no GPU, read-only tools and
inputs, and only its own outputs and temporary storage writable. Forbid
external resources in drawings. Bound each worker to 300 seconds. Kill
and reap the process tree on timeout and clean scratch only after confirmed
exit. Keep the original plan, stage receipts, failures and outputs locally;
do not open old corpora, ledgers or `TEST`. No installation, acquisition,
model use, training, paid work or uploads of run material.

Only with a verified evidence chain may unsupported notation, engraving
defects, uncertain ink or failed delivery be held as individual cases.
Stop the entire check on uncertain provenance, isolation or integrity,
including missing records, a failed no-op redraw, crop replay drift or
doubt about shared checks. Also stop on failed controls, broken bindings,
tool errors, timeout or incomplete cleanup. Do not retry automatically.
Keep the first stop and document the cause and correction before any new
attempt. A changed question or criterion needs a separate disposition,
not a relabeled success. Require
independent review of the checks and the final local disposition, including
a separate recount. Keep private artifacts on the machine; follow
[the privacy boundary](requirements.md#omr-req-015-privacy-and-fixture-provenance)
for any public reporting.

## Compare original and resampled inputs at known positions

For [#2283](https://github.com/hcoona/three/issues/2283), can a reader be
given the evidence on **both** sides of each edit if the system positions
are supplied? Which of those comparisons lose support on resizing? This
is a separate development diagnostic, not a blind result. Require an
active [Delivery Wave](../../../../../docs/delivery-wave.md) entry for
this contrast and independent review and acceptance of both that entry
and this procedure on `main` before implementation, access or execution.

### Hold the system boundaries fixed

1. Use only the sealed [exercise panel](#offline-piano-exercise-check)
   and its supporting records. Before opening inputs, fix the expected
   private receipt digests, method and controls. Verify the original
   successful completion, full inventory, versions, fixed drawings,
   answers, page bytes, geometry, per-page spacing estimates and decisions
   by identity, not enumeration order. Require the exact 60 page keys,
   180 system positions and 120 directed single-edit pairs, including
   the original four families and both endpoints of every pair. Keep the
   original page holds and blind results unchanged. No replacement pages,
   new engraving, detector invocation, adjustment or selection.
2. Use the three recorded ten-line extents on each page. For the exclusive
   bottom `b` of one system's staff lines and the inclusive top `t` of the
   next, cut at `floor((b + t) / 2)`. Require ordered, separated staff
   bands. Use the full width, page top, two cuts and page bottom as three
   half-open strips. Never move a cut to retain a cue. Freeze these exact
   boxes once per page for both views. Report differences between editions.
3. **K (known position):** keep the original 8-bit grayscale pixels at
   their original size. Require exact ordered concatenation to the decoded
   page. This is necessary but insufficient: a cut through an arc or a
   negative search region can leave the joined page intact while neither
   strip provides the necessary observation.
4. **S (same position, resampled):** resize each K strip using the sealed
   page's positive finite W8 staff-space estimate. Use the original
   [resize rule](../src/sheet_music_omr/training/w8_runner.py) for each
   dimension: multiply by `14.0 / estimate`, round to nearest integer
   (ties to even), take at least 16, and use Pillow 13.0.0 bicubic
   resampling. No other change. Verify both views' actual dimensions,
   order and decoded bytes by independent reconstruction. Report identity
   sizes and unchanged outputs separately.

### Check both views against the same print

- Preserve the [original evidence checks](#freeze-and-check-the-evidence).
  Bind each view to its own frozen edition. Only rasterize the existing
  drawing and copies with named objects suppressed or isolated, with the
  same resources and no reflow. Require exact no-op pixel equality and
  agreement with the sealed full-page checks. Keep the same local regions,
  including absences, neighbors, shared stems, repeated heads, both
  fragments of a crossing and all physical endpoints. Apply the original
  signal thresholds in each view. Verify the sealed mapping: subtract
  the strip origin, scale each axis by its actual output dimension divided
  by its input dimension and divide the mapped **original** arc extent
  into three equal horizontal spans. Assign output pixels by center to
  half-open regions, including the lower edge and excluding the upper.
  Test a boundary at 10 and two thirds (column 10 is on the left) and
  at 10 and a half (it is on the right), where one pixel decides whether
  the left span reaches four. Require unique, complete delivery to the
  correct strip. A failure in a supplied strip is not a failure of
  automatic localization.
- Separate visible signal from strict preservation. For each object, take
  every page pixel that gets lighter on suppression, not just differences
  of at least 64. Check containment first. At unchanged size, verify the
  corresponding bytes directly. For a resize, replace just one original
  pixel with its suppressed value and compare the actual resized bytes
  with and without that change. Require a difference for **every** such
  pixel. Stop that object's search at the first counterexample in order
  of increasing difference, then page row and column. Record tested and
  untested counts, and separate weak first witnesses from strong ones.
  A point with no independent effect need not mean a missing note.
- Exercise intact and damaged controls before relying on the measurements:
  a wrong midpoint that still reconstructs the page, a split negative region
  with both heads intact, a cut tip with enough surviving ink, an ambiguous
  or missing fragment, a size-preserving substitution, and a reversed or
  duplicated pair. Include identity and nonidentity sizes, a successful
  per-pixel check, loss of a weak contribution despite a passing signal
  test, and an actual threshold failure. Bind previously verified controls
  only for unchanged methods and assumptions.

Report all pages, systems and pairs, with the original held stratum
separate. Among pairs passing the original whole-page checks on both
sides, tabulate K by S within each family. Complete support requires
both pages, all protections and local checks, strict preservation and
distinct ordered grayscale inputs, including dimensions and boundaries.
Record a demonstrated failure even if another item is uncertain; with
neither full support nor a demonstrated failure report unknown. Keep
all nine combinations, including zero cells. Count lost and newly met
local criteria separately. Report collisions by count, dimensions and
complete bytes, and changes outside the edit regions. A signal-only
diagnostic cannot upgrade a failed pair.

Only full support in K for every initially supported pair establishes
that these cuts suffice on that set. Only a K pass and an S failure
establish a loss on resampling for that pair. Never infer gain from a
held page or missing observation. Compare with the original blind totals
only as context. These controls establish neither recognition quality nor
eligibility for training or independent evaluation.

Apply the [local isolation, review and stop rules](#run-locally-and-stop-safely)
in a fresh private root, with only this panel and its supporting records
mounted read-only as data. Preserve prior runs and ledgers. Freeze the
checks, input bindings and intended contrasts before measurement. Stop
the entire check on missing or mismatched records, divergent replay,
failed controls or uncertain integrity. Require a separate recount and
independent review of the local disposition. No other music, installation,
acquisition, model, training, GPU, cloud, paid work or run material upload.
Keep results and failures private, including aggregate outcomes.

Neither offline exercise check permits uploads. Subsequent use of the
sealed K strips for [paired first readings](training-protocol.md#read-both-printed-versions)
is governed separately, including the
[private inference boundary](requirements.md#additional-w9c-development-backends).
This does not reopen either check or release its run directory.

## Compose the training and reading sets

For [matched practice](training-protocol.md#train-on-matched-piano-practice),
use original, programmatically written two-staff piano miniatures. For
[offline CPU practice](training-protocol.md#what-can-vary-between-experiments)
the notation question can change between studies. Within a work, vary only
the intended notation and check both its presence and absence. Between
works, vary actual rhythm, melodic motion and context at breaks. Changing
only the author, seed or key is not an independence test. These exercises
address controlled notation, not the variety of existing editions or
camera images. Do not import another corpus or relabel earlier examples.

- Freeze the work groups, generators, coverage and hold rules before
  fitting. Use one complete grand-staff system per page, with single-
  and two-page pieces. The latter test cross-system joins without requiring
  a detector. Do not claim automatic localization. Include single lines,
  entries and exits, repeated pitches with and without ties, shared-stem
  chords and independent material on the other staff. Vary placement.
- Pair ordinary and changed training versions by parent work. Keep all
  related versions, including transpositions, in one role. Use separate
  authorship and musical rules for the reading set, without access to
  fitting material, predictions or selection. Keep the assignment and
  answers out of training. Generate those works only after locking both
  readers. Independently screen works, templates, phrases and transpositions
  within and across roles and against earlier candidates, including holds.
  Use prior music only for exclusion. Record unknown pretraining exposure.
  Quarantine unresolved groups. Do not claim independence from an
  unverified historical corpus.
- Bind each printed version to its own prior symbolic answer. Check the
  two staff clocks, member identities, chords, attacks and directed ties
  against the exported notation, actual breaks and system reassembly.
  Use the installed, isolated Verovio renderer and verify the actual page
  and final reader input, including heads, stem direction, both sides of
  a break and negative cases. Retain the [ink checks](#offline-piano-exercise-check)
  where applicable. Losing a stem while retaining its head can erase the
  voice cue. Reject that pair rather than teaching an unsupported answer.
- Before sealing, keep every required variant or hold the entire group
  with reasons. Check support again after holds. Freeze one primary
  edition per reading work. Use the other versions for the planned paired
  checks, never as extra works or substitutes. Do not replace difficult cases.
  A bad reference discovered after sealing stops the affected inference;
  a bad reading stays in the denominator. Keep all material private.

## Specific exercise designs

Use these with their [corresponding comparisons](training-protocol.md#specific-piano-practice-designs).
A design can illustrate a control without authorizing reuse of its materials.

### Write new pieces for a follow-up

For the [frozen practice readers](training-protocol.md#check-ordinary-piano-reading-after-training),
use a separate, prospective **post-fit** set. The original pre-fit freeze
still governs the training study. Do not extend it, revisit its readings
with a model or pool the results. This new question concerns ordinary
piano notation, not just passages selected for a second-voice edit.
An untied repeated note can be wrong even when the number of heads is
right. Original scores let us specify both attacks and check the absence
of a connecting arc. Another edition of an existing work cannot establish
that answer for the page in hand.

Before generating these pieces, privately fix independent authors and
musical rules, family and work counts, placement, the comparison and
exclusion rules. Keep authors away from earlier music and predictions.
Use **one** edition per new work, without requiring a mate. Retain the
page, notation, image and isolation checks above. Screen against the
previous fitting and reading sources and within the new set in a separate
role. Hold unresolved links, ambiguous marks and incomplete works with
reasons. Do not replace them. Count shared templates as families.

Freeze the qualified pages, order, answers, family groups and reference
addresses before any reader sees a piece. Include single- and two-page
works, both hands, ordinary single voices and chords, real reattacks and
ties both within and across systems. Include a separate second-voice
check. Count opportunities by **work** as well as by member and verify
that every required support threshold is attainable on the designated
works. Printed opportunities are not evidence that a reader got them right.

### Pair written octaves

For the [written-octave comparison](training-protocol.md#learn-the-written-octave),
use the [original miniature checks](#compose-the-training-and-reading-sets)
with these changes. Test the pitch **written on the staff**, not an
[ottava direction](text-format.md#category-encodings) or playback. With
an ordinary treble clef, E5 is in the top space and E4 on the bottom
line. The letter is the same; either height can be correct for its page.
A performance file or another edition cannot establish which was printed.

- Keep the control's admitted fitting parents in their original role.
  Reuse verified unchanged slots. Replace only specified written pitches
  and their corresponding images and labels. Retain low E and F, spread
  high E and F across works and positions, and preserve other notes,
  rhythm, voicing, chords, directed ties, stems, breaks and page count.
  Verify each changed edition, including the assembled score and the
  actual staff-relative height of the changed heads. A clipped stem or
  an accidental new unison invalidates the comparison. Report the actual
  pitches displaced, not just the pitches added.
- Independently compose new high and low reading editions that differ
  only in the specified written octave at a fixed musical address.
  Keep the clefs fixed, without octave shifts. Check the rendered page,
  both final inputs and the distinct answer at the changed position.
  Record collateral engraving changes; these pairs are not proof of a
  single-pixel cause. Include separate protection works without the
  octave edit. Confirm attainable reference coverage by work and family.
- Screen against both fitting versions, earlier reading sources and
  other new works. Hold both editions on unresolved overlap, incomplete
  coverage or reference ambiguity. Never replace held cases or use
  predictions to decide eligibility. Keep all scores, weights and
  case-level evidence private.

### Cross chord and rhythm edits

For the [practice rotation comparison](training-protocol.md#vary-the-print-across-practice-passes),
apply the [original miniature checks](#compose-the-training-and-reading-sets)
to new works with two independent edits. In one staff, change the upper
member of a shared-stem chord between two written pitches. Keep the lower
member, duration and stem direction. In a separate measure on the other
staff, write one half note or two untied quarters at the same pitch.
Preserve everything else in the notation, including breaks and directed
relationships. Verify each of the four answers against its own engraving
and actual processor input. Check the two heads, shared stem, open or
filled heads, second attack and absence of a connecting tie. Record
collateral layout changes. A different label without visible evidence
is not a valid contrast.

- Group fitting works in blocks of four with the same number of pages.
  Assign the four combinations once per block per pass in **each** arm.
  One arm keeps each work's assignment for four passes. The other starts
  with that assignment and visits every combination once per work. For
  example, alternating only the two diagonal combinations balances both
  factors over four visits but never varies one without the other.
  Hold the whole block on a failed version. Do not replace held works.
- Use separate authors and musical rules for reading. Screen prior and
  current fitting and reading sources, including held versions, for
  common works, templates, phrases and transpositions. Do not use old
  questions for fitting, selection or another inference. Withhold all
  versions of unresolved works. Include unedited protection pieces,
  single and multiple voices, single and two-page music, ordinary low
  and high notes, real reattacks and ties within and across systems.
  Before training, fix a deterministic primary-version rule by work
  index, independent of the generated music and holds. After generation
  and holds, bind the resulting primary version of each retained work
  and its complete set. Verify attainable support and freeze the actual
  pages and answers before any reader sees them.

### One spacing revision

Only under the [one-time printing exception](training-protocol.md#recheck-one-printing-before-fitting),
use the entire frozen mixed-meter fitting roster and the **same** symbolic
and MusicXML bytes. Change only Verovio `spacingLinear` from `0.25` to
`0.12` globally. Keep the canvas, scale, planned breaks, authors, works,
versions and blocks fixed. Reducing horizontal spacing can prevent a page
break but can also obscure a stem. Page count alone cannot qualify a page.

Retain every prior failure. The old prints remain ineligible. Only a
pagination hold may be reconsidered on the new print. Carry all other
holds forward, including whole blocks with unresolved musical overlap.
Check the new printing of **every** version, not just failed pages.
Recheck notation, actual breaks, visible marks, negatives and the actual
processor inputs and supervision required for the retained sets. Apply
the original whole-block rejection rule again. Never combine old and new
prints. Use the same setting for the entire new reading set, generated
only after all three readers are locked. Do not change its frozen rules
or replace any hold.

### Cross three cues at a chord

For the [joint chord comparison](training-protocol.md#learn-a-chord-and-its-incoming-tie-together),
use the [original miniature checks](#compose-the-training-and-reading-sets)
with new works. A single bass note ends one bar. The next starts with
a shared-stem dyad whose lower member repeats that pitch. Use three bits:

- **H:** choose the nearer or farther upper member. Fix the lower pitch.
- **D:** write the dyad as a quarter or half note. Exchange durations
  with a different single note that follows it to fill the three beats.
  Keep the dyad onset fixed and verify the following note's new onset.
- **T:** reattack the lower pitch or tie it across the barline. The upper
  note always attacks. Verify the tie on the correct member, including
  both fragments at a system break. Check the absence of a connecting
  stroke for a reattack.

In each intact block of eight fitting works, keep the same lower pitch,
upper alternatives and page count. Assign each duration and tie combination
twice. In the control let H be the exclusive OR of D and T: two copies each
of 000, 011, 101 and 110. In the other arm change only H for one of each
pair, giving all eight combinations once. Every two-bit table matches, yet
only one arm sees every triple. Freeze the allocation without consulting
predictions. Hold the whole block if a required version fails.

For each independent contrast work, use one predetermined primary and
three neighbors, each flipping just one bit. These four are not the full
eight. Require both control-covered and omitted primaries, varied music,
both page counts and separate protection pieces. Screen all prior and
current groups, including held variants, for shared works, templates,
phrases and transpositions. Withhold unresolved groups without replacement.
Verify each version's own MusicXML clocks, member targets, filled or
open heads, common stem, arc contacts, actual breaks and final input.
Preserve everything outside the specified notation edits. Record layout
changes. The duration comparison changes two written values; it cannot
isolate head fill as a cause.

### Switch the anticipated member

For the [upper-member follow-up](training-protocol.md#read-a-tie-into-the-upper-member),
use an entirely new, independently authored population under the
[original miniature checks](#compose-the-training-and-reading-sets).
Keep the dyad pitches fixed within each contrast work. In the primary
version, the preceding single note matches the upper pitch. Give each
work three separate neighbors:

1. Change the preceding note to match the lower pitch. If tied, move the
   connection to that member; the other member must attack.
2. Exchange the dyad and following single note's quarter and half values
   as in [joint practice](#cross-three-cues-at-a-chord).
3. Add or remove only the tie. With no tie both chord members attack.

For example, if a single note continues into the upper pitch, repeating
the lower pitch from the preceding bar instead can leave the same number
of noteheads, attacks and ties but changes which key to hold. Require
both durations, both tie states, within-page and cross-page connections,
and independently written protection works in each family. Before
generation, freeze minimum numbers of tied primary works and families
for both within-page and cross-page member switches. Require them after
holds, before inference. Untied primaries alone can show both tie states
through the third neighbor without ever moving a tie to the lower note.
Report the tied switches separately; require enough comparable pairs
to rule out always assigning the tie to the upper note.

Screen all prior candidates, including held versions, and the new population for
shared works, templates, phrases and transpositions. Hold unresolved
groups without replacement. Never supplement an earlier panel.

Check member-specific notation, clocks, actual ink, supporting and absent
arcs, processed inputs and collateral layout as in joint practice. Across
a break the preceding note can change without changing the next page
when there is no tie. When the tie moves, verify both fragments and the
corresponding carry. The reader still receives only its own accepted
history. No label from another page or version may stand in for a missing
visual distinction.

### Cross member and tie within a work

For [practice on both members](training-protocol.md#practice-both-members-in-the-same-music),
use the [original work checks](#compose-the-training-and-reading-sets)
with new four-beat piano miniatures. Vary the melodic motion, accompaniment
rhythm and passage across the barline **between** works. Check the actual
onsets and intervals: changing an author's name or transposing the same
figure does not change its rhythm or contour. Before generation, specify
minimum variation in the actual motion, accompaniment pulse and context
at the break among **cross-page** contrast works, separately for fitting
and reading. Check each minimum again after exclusions. Stop on shortfall;
within-page variation cannot substitute. Never use a background code to
set the answers. Screen for shared works, phrases, templates and shifts
within and across sets, including earlier candidates and holds. Keep
unresolved groups out without replacement.

**Within** a contrast work, keep the dyad, its written duration and the
surrounding music fixed. Use all four combinations:

| Preceding single note matches | With a tie               | Without a tie |
| ----------------------------- | ------------------------ | ------------- |
| Lower member                  | Hold lower, attack upper | Attack both   |
| Upper member                  | Hold upper, attack lower | Attack both   |

A reader might follow the arc for the upper note but guess from the
accompaniment for the lower note. Changing the preceding pitch once and
toggling only the upper tie can miss that shortcut. Compare both columns
in **each** row, and both rows in each column. The opt-in
[member edits](../src/sheet_music_omr/synthetic/member_contrasts.py)
produce these four symbolic versions from a plain, untied source. Their
background description is not an independence test.

For reading, designate an upper-match primary before generation. Include
the four versions above and a fifth that only exchanges the primary
dyad's quarter or half value with the following single note's other value.
Keep the last quarter in place. This is a timing contrast, not a complete
second set of four or a test of head fill alone. Count the work once.
Keep separate protection works with a single-note join and a dyad elsewhere.

Preserve the [member switch checks](#switch-the-anticipated-member) on
every applicable edge. Require both primary tie states, both durations,
within-page and cross-page joins, and protection in each reading family.
Freeze minimum work and family counts per condition, including actual
tied switches in each layout, and require them after holds. Check both
staff clocks and reassembly, native notation, visible ink and absences,
both arc fragments at a break, processed pixels and collateral movement.
A wrong division of measures between pages is grounds to hold a work even
if its page count is right. A contradictory member identity stops the run.

## W9c paired score and image qualification

The hypothesis for [#2283](https://github.com/hcoona/three/issues/2283) is
that changing engraving and residual scan artifacts while holding notation
fixed improves transfer to real pages. Require the local W9c
[Wave entry](../../../../../docs/delivery-wave.md) and both this section and
the [training comparison](training-protocol.md#w9c-matched-data-comparisons)
on `main` before execution. This is separate from the closed W4–W6 runs.
Preserve their ledgers, limits and input bytes. Use the W9 workstation, locks,
immutable manifests, scratch cleanup and stop conditions. Never open `TEST` scores, images or predictions.
Only the fresh intake exclusion check below can read exclusion metadata.

The separately authorized [development backends](training-protocol.md#w9c-development-backends)
may also use the designated local CPU for these steps, with the same
isolation, tool and input checks. Keep intake, exclusion, rendering,
qualification and work assignment local. An Azure job may consume only the
allowlisted synthetic inputs for its role, never the source archives or
exclusion data. Verify the actual worker's processor and loss against the
locally qualified example before fitting. A changed image, effective
supervision or renderer binding invalidates the comparison.

### Identify works before generating variants

Use two separately named populations. For historical W6 comparisons,
use only previously admitted W6 `permissive` sources. Reconcile each exact
source with the pinned archive member, W6 crop provenance, license, split
and previous intake evidence. Establish prior exclusion through authenticated,
already recorded digest and non-notation identity checks on the same inputs.
Preserve W6 work groups and splits. Stop if that evidence cannot be verified.

For the separate **fresh PDMX intake**, apply the following before drawing
any variants. Historical admission neither admits nor vetoes a candidate.
Keep the original W6 and W8 manifests, partitions and results unchanged.

1. Freeze the local archive and index digests, implementation, environment,
   screening rules, grouping and split recipe, and exclusion inputs in a
   private run manifest. Use the staged W1 PDMX release only. Verify its
   pinned checksums and record SHA-256 for both files. Use a fresh, isolated
   offline directory. Apply W9 timeouts, process cleanup and ledger guards.
2. Apply [OMR-REQ-021](requirements.md#omr-req-021-rights-segregated-symbolic-intake-and-test-exclusion)
   using the W6 metadata-only exclusion path. The sole fresh exclusion read
   covers the [pinned digest manifest](training-protocol.md#expanded-w4a-intake-canonical-work-split-and-20k50k-crop-packaging)
   and non-notation batch status. Verify the manifest hash, exact seven IDs,
   both stored raw-file hashes per ID, unique accepted status and usable
   identity for each ID. Bind the status snapshot and all usable source
   and workspace aliases. Never follow those locators. Do not reopen or
   rehash underlying gold files. Unlike W4a live file verification, this
   establishes exclusion against the frozen identities and bytes recorded
   in the manifest only. Never open `TEST` scores, images or predictions.
   Stop on missing, ambiguous or changed exclusion inputs. Keep the
   exclusion operation separate from rendering, training and inference.
3. Retain the W4a rights, piano, scope, parse, canonical conversion and
   coverage checks. Require a unique metadata row and regular archive
   member, W6 permissive filters, explicit composer and work title.
   Reject generic fields including missing-value sentinels. Never fill
   a missing composer with the artist or uploader. Screen alternate
   titles and credits as possible matches. Reject conflicts or unresolved
   identities. Check batch IDs and raw and extracted hashes before notation
   conversion. Apply the shared W6 composer alias and scoped catalogue
   checks to every available identity, including XML metadata, before
   profiling. Reject a matching candidate and count the reason.
4. Record the complete selection funnel, member, rights, identity, raw and
   extracted hashes, canonical score and XML hashes, coverage and decision
   for each applicable stage. Reject lossy round trips and flag parse
   warnings for reconciliation before use. Group exact duplicates, aliases,
   arrangements and near duplicates across the candidate population.
   Include transposition-aware note and duration comparisons to verified
   `TRAIN_DEV` references. Freeze the comparison rules and thresholds before
   the scan. Quarantine uncertain or development-matching groups in full.
   No `TEST` notation comparison is permitted.
5. Assign connected works and shared composer identities together to
   fitting, monitoring or held-out synthetic evaluation by a frozen
   deterministic rule. Record seed, membership and effective counts.
   Check the complete retained manifest again against the exclusion
   inputs and all partitions before releasing any rows to rendering.
   Abort on an admitted overlap, cross-partition link, unverified
   provenance or changed binding. Keep private metadata out of public
   reports. Report aggregate exclusions only.

For fresh intake, resolve the explicit composer and work title from
the staged index or the corresponding XML metadata. A blank, generic
description or sentinel supplies no evidence. Keep original fields and
require a meaningful composer credit and work title together in at
least one record. A missing duplicate field in the other record need
not veto that identity. Never substitute a performer or a filename.
Before profiling, bind the resolution, all alternate pairings and
exclusion results. Freeze corroboration and normalization rules before
the scan. Check numbers, catalogue scope, movement, key and attribution
conflicts. A shared surname, title fragment or matching uploader
assertions alone cannot resolve a disagreement. Quarantine uncertain
credits, anonymous arrangements and conflicting records. Do not infer
rights from identity. Report recovery and rejections by rule.

For an extension, retain the previous manifests and quarantines. Repeat
grouping and development screening across old and new sources together.
Keep existing assignments. Assign a connected component touching one
previous partition to that partition. Quarantine a component joining
different partitions. Use the frozen split rule for wholly new
components. Audit the final partitions again before release.

For both populations, freeze the source roster and work groups before
annotation or layout. Check aliases, catalogues, arrangements, transpositions
and near-duplicate note and duration sequences across sources and development
references. Preserve each population's partitions. Quarantine uncertain
matches or groups spanning splits. Record overlap with parent training,
monitoring and prior development separately. Count a work once across
variants. Keep the following external inventories separate.

- Keep other local inputs in separate private inventories. Require item and
  edition identifiers, origin, use rights and hashes, plus a verified
  exclusion check before use. A title match cannot establish equivalence.
  Reject unknowns. Stop on any admitted overlap. Do not acquire sources,
  execute embedded code, resolve external references or install tools.
  Use network-isolated, time-limited readers on read-only copies.
    - Reserve existing public-domain Mutopia engravings for a layout check
      outside fitting and selection. Match the printed edition to its source,
      reconcile actual system breaks, written ordinals, repeats, annotations
      and carried state against independently checked notation. Without those
      checks report layout only. Do not execute LilyPond input or derive
      labels from a prediction. Report prior exposure and unknowns.
    - For eligible IMSLP scans retain only provenance and aggregate Tier R
      appearance statistics. Exclude covers, digital engravings, duplicates
      and unsuitable pages. Separate raw scans from rectified inputs.
      Do not use scan pixels as backgrounds, training examples or references.

### Qualify the actual image and target together

Separate two uses of the renderers. For an **engine comparison**, keep
all cross-engine requirements below. For **within-engine pairs** on
fresh PDMX, apply the same checks to each eligible engine independently.
An absent or ineligible sibling cannot qualify or disqualify a rendering.
Pair each clean rendering with its own registered scan. Use the actual
page, system and written measure spans of that engine. Reslice the
frozen post-injection score at verified breaks and require exact full
reassembly, native round trip and system targets against that source.
Never use a renderer's altered score or a prediction as the reference.
Do not merge different spacers or waive a category failure. Where a
check requires agreement between engines, require it between views
of the same rendering instead. Retain its original mask and validate
the effective supervision under the
[training procedure](training-protocol.md#w9c-matched-data-comparisons).

Keep sound renderings with harmless visual variation only when every
supervised mark and its attachment remain unambiguous in every retained
view. A cut label unrelated to the target need not veto legible notation.
Reject uncertain boundaries, occluded targets, missing or extra marks,
and ambiguous attachments. A system without fingerings may serve as
verified negative support. It earns no positive fingering credit.
Report dropped and unsupported content by scope. Do not use a
within-engine pair as evidence for the effect of changing engines.

1. Bind the source, canonical score, injection log and post-injection
   MusicXML bytes once per variant. Pass the same bytes to both engines.
   Preserve W4b validation, W4c round trips, W6 engine eligibility and
   each engine's original category mask as immutable provenance. Use
   isolated, installed tools only. Bind versions, fonts, settings and random
   seeds. Keep the MuseScore lock and preference checks.
   Use fresh private output roots, a `300 s` renderer worker deadline and
   process-tree cleanup. Reject unsupported facets. Report single-engine
   coverage separately, including rare notation excluded from pairing.
2. Reconcile every source measure and note anchor with actual system geometry.
   Require identical ordered blocks, options, effective supervision under
   the [common mask](training-protocol.md#w9c-matched-data-comparisons),
   incoming header and carry, and outgoing state for each paired system.
   Preserve true page and system coordinates. Compare the actual processor
   outputs and reject differing non-image prompt tokens (including page
   and system numbers) or differing target tokens. Record image grid sizes
   separately. Report reflow at the measure level. Exclude open boundaries
   that cannot be verified.
3. Start with fingering. Check target digits, staff and note attachments
   against painted glyphs on the clean page, the `14 px` system crop and
   the actual processor image. Verify local ink by comparison with a
   glyph-suppressed control with identical geometry, or by direct independent
   inspection of the final pixels and anchors. A valid symbolic export,
   nonempty SVG group or glyph box alone cannot pass this check. Reject
   missing, clipped, ambiguous, displaced or extra printed digits. Never
   silently delete a target. Record unchecked categories explicitly.
4. Exercise positive, absent, substituted, chord-stacked, clipped and
   wrong-note controls, including tuplets, measure numbers and handwriting
   as distractors. Require all expected decisions and unchanged unrelated
   ink for suppression controls. Freeze the audit sample by work and engine
   before inspection. Inspect the image before comparing with the target.
   A false acceptance stops that check and quarantines its dependent batch.
5. Pair each accepted clean page with seeded W4d Tier R variants. Co-warp
   the boxes, retain byte-identical notation and recheck crop containment
   and visibility after processing. Bind the clean image, transform and
   final image digests. Use synthetic material for clutter. Keep Tier R
   bounds fixed or estimate parameters from training works within each
   fold. Never fit to held-out pages. Report attempted, rejected and
   retained works, systems and measures by engine, condition and reason.
   Small feasibility checks cannot establish Stage S3 acceptance.

### One grand staff system per page

For fresh W9c within-engine pairs only, allow an additional layout with
one complete piano system on each physical page. Keep the ordinary W4c
multi-system layout as the control. This exception changes page breaks
and the crop boundary for the isolated layout. All source, partition,
isolation, reconstruction, supervision and visibility checks still apply.

1. Before rendering, freeze fitting works, prior use, engines, versions,
   styles, limits, seeds, measurement rules and controls. Bind the verified
   native spans of each multi-system control. Report unsupported controls
   and over-limit works. Never truncate a work to fit a page limit.
2. Keep the entire post-injection score in one job per rendering. Preserve
   measure order, attributes, annotations, staff and note identities. Mark
   each successive system start as a page break. Bind the exact input and
   verify that restoring the original breaks reproduces the source.
   Reject reflow, missing or extra systems, blank pages, incomplete spans
   and changed musical content. Require actual page geometry and the native
   round trip. Never restart a passage with an empty carry.
3. Match layouts for diagnosis by work, source, engine and written span.
   Verify order, blocks, effective headers and incoming and outgoing state
   against the full source, including ties and slurs across new pages.
   Check actual coordinates separately before excluding only page and
   system numbering from this diagnostic comparison. Test a crossing
   relation, lost state, changed note, false coordinates and missing span.
   Retain true coordinates in every prompt, target and receipt.
4. Freeze a rectangular crop rule that leaves space for outer marks on
   all four sides. Check the entire native page for omitted ink. Preserve
   measure anchors, heading ownership and the page spacing procedure.
   Recheck containment and attachment on the clean and registered scan
   views, including actual processor inputs. Keep a target clipped by the
   page, a cropped direction and an unrelated instrument label distinct.
   Hold unknowns. A single-system page alone proves no mark is legible.
5. Count each original opportunity once, including failed renderings.
   Report matched, lost, recovered and unresolved spans and works, ink
   and assignment errors, supervised positions, image tokens, raster
   counts and comparable elapsed times by engine and view. Separate
   selected failures from representative coverage and replays from new
   timings. Retain private inputs, receipts and failed controls under the
   existing W9c rules. Stop on a false acceptance or broken binding.

## Shared staff evidence

Can a non-piano part supply **both sides of a verifiable reading question**?
For example, keep four eighth notes in order. Join all four, then join
them in two pairs. Can we establish the middle connection in one image
and the break in the other without changing the notes?

This is a source and image feasibility check, not W9c intake or a new
reader. Require the applicable [Wave entry](../../../../../docs/delivery-wave.md),
the [limited exception](requirements.md#omr-req-021-rights-segregated-symbolic-intake-and-test-exclusion)
and the independently reviewed protocol on `main` before implementing or
executing the study, including acquisition. The original #2554 local check
and the [Mutopia](#mutopia-snapshot) and [quartet](#openscore-quartet-snapshot)
acquisitions are closed. Each new study needs its own grant. Keep W9c's
Mutopia layout check separate. No outcome here
qualifies a source for training, changes a mask or counts as recognition
or transfer evidence.

### Mutopia snapshot

The [local-only study](https://github.com/hcoona/three/issues/2554#issuecomment-7852235596)
had no staged Mutopia material. For [#2558](https://github.com/hcoona/three/issues/2558),
separate **public transport** from **offline use**. The question is whether
verified non-piano passages from this edition can support the same staff
contrasts. This is not permission to install or run LilyPond, fetch other
sources, change the music criteria or combine results with OpenScore.

**Fixed inputs.** Bind the [official source repository](https://github.com/MutopiaProject/MutopiaProject/blob/f0ea248460277d69abe497f962c492d35886b1d4/README.md#L1-L9)
to this [commit and root tree](https://api.github.com/repos/MutopiaProject/MutopiaProject/git/commits/f0ea248460277d69abe497f962c492d35886b1d4).
The pin identifies source bytes, not the author or license of each file.
Use exactly these two URLs, tree first:

```text
https://api.github.com/repos/MutopiaProject/MutopiaProject/git/trees/a6fce688234e7bfaf75144536c6727b8bdcfa614?recursive=1
https://codeload.github.com/MutopiaProject/MutopiaProject/zip/f0ea248460277d69abe497f962c492d35886b1d4
```

**Acquisition.** In a fresh private area outside Git, use a dedicated
downloader with no access to private inputs, score processing or exclusion
data. Send only unauthenticated HTTPS GETs to those exact targets with
certificate and host verification. No credentials, cookies, proxy settings,
redirects, automatic retries, repository checkout or execution. Request
identity encoding. Require a complete, unencoded 200 response, enforce
a 300-second wall limit per request, and stop on rate limiting. Never use
a branch tip, substitute mirror, secondary download or link from a file.

Use one persistent, exclusively locked, append-only ledger for this pin,
outside individual attempts and separate from all settled ledgers. Freeze
its location, pin, code and client environment before the first request.
Start at zero only after verifying there is no earlier attempt. On resume
reconcile the ledger, live workers, files and receipts before doing anything
else. Fail closed on a missing history, ambiguous balance or competing writer.

| Target | Maximum requests | Reserve and enforce per request |
| ------ | ---------------: | ------------------------------: |
| Tree   |                2 |                          16 MiB |
| ZIP    |                2 |                         496 MiB |

Before **each** request, including retries, durably reserve a request and
its full byte allowance. Check both the target and the cumulative 1 GiB
ceiling. Never refund, even on interruption. Bound the response body while
streaming, including errors and unknown lengths. Stop rather than exceed
the reservation to establish completeness. Record status, observed bytes,
SHA-256, time and disposition. Keep failed or unresolved starts, marking
unavailable observations explicitly.
Discard partial data from use. Reuse verified bytes without a request.
Stop on integrity failure or unexpected behavior; retry only a settled
transient failure within the remaining allowance.

**Verification.** Verify the complete, non-truncated recursive tree before
requesting the ZIP. Require its root ID and independently rebuild the Git
tree IDs bottom-up from immediate names, modes and object IDs in Git order.
Reject duplicate, unsafe or conflicting paths and malformed records.
Archive container bytes can vary; preserve the original SHA-256 and verify
content against the pinned tree, not against a fresh hash alone.

In network isolation, inspect the ZIP as data without unpacking a working
tree. Require one revision-bound root and unique, safe member paths. Reject
encrypted entries, traversal, collisions and type or size inconsistencies.
Never follow links, submodules, includes or external references. Reject
more than 100,000 entries, over 2 GiB total uncompressed size or a source
larger than 8 MiB. Enforce limits on both declarations and actual reads.
Inventory the tree's regular `.ly` files, including missing or unsupported
ones. Match each candidate by exact path, regular-file mode, size and Git
blob ID of the uncompressed bytes. Record the member SHA-256. Stop on
missing candidate bytes, an object mismatch or an unverified revision.

**Offline handoff.** Keep mixed-license bytes in quarantine, not in a
`permissive` manifest. Do not infer a dedication from a composer's dates,
a site listing or a free download. Check the [edition terms](https://www.mutopiaproject.org/legal.html)
against literal, self-contained contribution metadata. Accept only
unambiguous public-domain dedications. Preserve every credit and rights
field, including conflicting or unreadable values; reject unresolved
cases. Do not derive music from an unchecked declaration. Before fetching,
exercise the ledger and verification path on invented inputs. Require
rejection of an uncharged retry, exhausted balance, incomplete tree,
wrong blob at the right path, duplicate member, conflicting dedication
and a passage that needs an include. A verified archive alone must never
suffice to admit a passage.

Close the network worker before opening exclusion inputs. Bind the verified
snapshot read-only in a new run and apply [sources and isolation](#sources-and-isolation)
to Mutopia alone, then [extract and verify](#what-one-example-means) with
the same controls and failure accounting. Keep grouping within this
snapshot; record possible earlier exposure and make no cross-source or
unseen-work claim. Retain the metering history, private evidence and
sanitized failure receipts. Verify worker termination and clean only owned
scratch. Report requests, charged and observed bytes, exclusions and the
separate source and image outcomes in #2558. Never infer a result from
a missing source or an unverified pair.

### OpenScore quartet snapshot

For [#2565](https://github.com/hcoona/three/issues/2565), can the same
contrasts be verified in first-violin parts from different quartet works?
The [Mutopia check](https://github.com/hcoona/three/issues/2558#issuecomment-7855183133)
had only one contributing group. This is a separate replication, not a
comparison of engines or a pooled result. Credit
[OpenScore String Quartets](https://github.com/OpenScore/StringQuartets/blob/2614b0b2958dd1ce3f52e172a43e5f4d0e29570f/README.md#license-and-acknowledgement).
The owner chose [v4.0.0](https://github.com/OpenScore/StringQuartets/releases/tag/v4.0.0)
to include newer transcriptions as well as legacy scores. It contains
both MuseScore generations. Do not fetch v3.0.0 to fill gaps.

**Acquisition and verification.** Require the #2565 Wave and this reviewed
procedure on `main` first. Use only the following two anonymous HTTPS
GET targets for this [commit and tree](https://api.github.com/repos/OpenScore/StringQuartets/git/commits/2614b0b2958dd1ce3f52e172a43e5f4d0e29570f),
in order. The [release record](https://zenodo.org/records/23661204) is
a provenance reference, not another download target.

```text
https://api.github.com/repos/OpenScore/StringQuartets/git/trees/7c07ae94554f2126c1d61c5f6ac2a85becaf2b2b?recursive=1
https://codeload.github.com/OpenScore/StringQuartets/zip/2614b0b2958dd1ce3f52e172a43e5f4d0e29570f
```

Apply the **Acquisition** and **Verification** rules of the
[Mutopia snapshot](#mutopia-snapshot) with the following substitutions
for this pin. Do not reuse its targets, files, ledger or balance.

- Use a separate persistent ledger. Reserve and enforce 16 MiB per tree
  request and 624 MiB per ZIP request, at most two starts each and
  **1.25 GiB** cumulative. Charge before starting and never refund.
  Require positive proof of complete framing, including the final blank
  line for chunked responses. Close the network worker before offline use.
- Limit the outer ZIP to 100,000 entries and 8 GiB expanded. Instead of
  LilyPond files, inventory regular `.mscx` and `.mscz` scores under
  `scores/`, the release README, license and necessary catalogue tables.
  Limit each of these members to 128 MiB. Verify all against Git, before
  using any of them. Keep the entire snapshot in quarantine.
- For `.mscz`, require a safe ZIP with at most 2,048 entries and 256 MiB
  expanded per container, 8 GiB total inner expansion per inventory.
  Reject duplicate, encrypted, unsafe, aliased or non-regular payloads.
  Require one unambiguous native score XML root, consistent with any
  container declaration. Never choose the first XML file by position.
  Limit each score XML to 64 MiB for either format. Enforce declared and
  actual bounds. Allow no further archive nesting, extraction to a working
  tree, external resources, entity expansion, plugins or score application.

Before fetching, exercise the actual meter and verifier offline on
invented inputs. Require rejection of missing history, uncharged retries,
exhausted balances, incomplete responses or trees, wrong blobs, conflicting
paths, unsafe inner ZIPs, ambiguous roots and contradictory rights.
Verify the two native paths separately. No transport result admits music.

**Offline intake.** In a new run bind the verified snapshot read-only.
Apply [sources and isolation](#sources-and-isolation), including the same
two-input exclusion check, to this snapshot alone. Require the pinned
score dedication and [CC0 text](https://github.com/OpenScore/StringQuartets/blob/2614b0b2958dd1ce3f52e172a43e5f4d0e29570f/LICENSE.txt),
and establish coverage for each contribution. Reconcile the score ID,
location, version, composer, work, set and movement against the bound
catalogue and native metadata. A missing duplicate field is not a
contradiction if the exact member and complete work identity are
unambiguous. Preserve all original credits and notices. Screen alternate
names, titles and catalogues, raw member and extracted XML digests and
identifiers. Distinguish a documented transcription credit from an
arrangement; a prefix alone cannot settle the role. Reject uncertain
coverage, conflicting evidence and unresolved identities. Propagate
holds through known work links, including early exclusions.

**Reading and disposition.** Bind the first violin from the written
instrument and part order. Reject an ambiguous role, transposing part,
unresolved context or incomplete passage. Do not substitute another part.
Use the [same two-beat studies](#what-one-example-means), not labels
for the original ensemble page. Bind each literal reader's supported
version, defaults and independent source checks before deriving windows.
Record unsupported measures. Keep all movements of one quartet together:
two movements with a verified pair each still support only one work.
Combine matching editions and transpositions across both formats before
sampling. Check this grouping and hold propagation on invented cases.
Use collection `OpenScore String Quartets`, full commit ID as version and
exact repository-relative score path for [selection](#falsification-and-reporting).

Retain private acquisition and verification receipts, including failures
and prior exposure unknowns. Check termination before cleaning owned
scratch. In #2565 report requests, charged and observed bytes, file and
movement losses by format, exclusions, source and image outcomes and
distinct verified groups per contrast after dropping each group. Do not
infer broad support, training eligibility or real-page transfer.

### Quartet context comparisons

For [#2571](https://github.com/hcoona/three/issues/2571), can we verify
more first-violin examples **without changing the question**? The
[previous disposition](https://github.com/hcoona/three/issues/2565#issuecomment-7858017963)
had 48 part-movement and 40 directory-name first stops, but only one
group supporting the beam-only question. The 939 bars without established
key context were a later loss. Do not add bars to files or turn first
stops into expected gains.

**Inputs and replay.** Require the separate #2571 Wave and this reviewed
procedure on `main` before implementation or execution. Apply the
[quartet snapshot](#openscore-quartet-snapshot) verification, offline
intake and reading rules, never its acquisition. Read only the same
staged v4.0.0 archive and the associated #2565 receipts, including held
metadata for the comparison. Reconcile the existing nonrefundable history,
Git commitments, release, members, tools and frozen decisions; no new
request or ledger. Use [sources and isolation](#sources-and-isolation),
including the single isolated metadata-only exclusion stage across all
conditions. Cover printed frames in both embedded and packaged parts.
Recheck the union against both frozen inputs within that stage. Never
follow a locator or use a passage before its own clearance. No condition
can override a protected match, a conflicting notice or an unresolved
link. Keep new decisions in a separate diagnostic overlay.

Before inspecting the archive, bind the previous program and results,
sampling, grouping, three interventions, controls and stops in the new
private manifest. Verify the old route on the same 196 native files,
including the unmatched catalogue row's hold, the six passed inputs,
21 bound movements, candidate addresses and three selected pairs.
Require the same inputs, reasons and answers, not just equal totals.
Stop on a mismatch. Previously seen examples are not new support.
If a dialect needs a structural inventory, freeze the exact adapter and
independent checks before applying it. No fitting to outcomes.

**Change only these decisions.** Carry the remaining checks forward even
when a former first stop clears. A second unresolved reason still holds
the item. Preserve original text, evidence, positions and raw counts
alongside each proposed interpretation.

- **M — movement boundaries.** Check whether extra display records,
  rather than extra musical bars, explain a part-frame offset. For
  example, MuseScore 3 can [write a separate rest display](https://github.com/musescore/MuseScore/blob/3224f342d12f4af8ea782e929c49f5ce85f97da6/libmscore/scorefile.cpp#L71-L80)
  and [distinguish it on read](https://github.com/musescore/MuseScore/blob/3224f342d12f4af8ea782e929c49f5ce85f97da6/libmscore/scorefile.cpp#L312-L333).
  Check the [version 4 reader](https://github.com/musescore/MuseScore/blob/7688c005ad963ba09ee715aae53dbc7e8c9d5ef8/src/engraving/rw/read400/staffrw.cpp#L60-L80)
  separately. Only discount a positively identified multi-measure-rest
  display record, never the underlying measures. Require an unambiguous
  part and master link, valid rest span and duration, complete matching
  written bar timeline, movement ordinals and section boundaries. Keep
  all credits and labels. Reject overlaps, crossings, missing or extra
  real bars and inconsistent time or music. Never repair by proximity
  or by dropping all rest measures.
- **W — work and directory.** Permit only a frozen, unambiguous spelling
  equivalence with the complete catalogue work and its exact edition,
  score ID, composer, parent set and native evidence. Check the whole
  directory component. Preserve distinct words, numbers, catalogue scope,
  tonic, alterations, mode and movement. For instance, a literal flat
  sign and its spelled-out equivalent can agree; a missing flat cannot.
  Never use a prefix, fuzzy match or filename to supply absent identity.
  Reject collisions and screen every original and proposed alias.
- **K — continuing key.** At an internal movement boundary, test the
  effective signature of the same continuous staff. A key lookup in
  [MuseScore 3](https://github.com/musescore/MuseScore/blob/3224f342d12f4af8ea782e929c49f5ce85f97da6/libmscore/keylist.cpp#L25-L36)
  and [MuseScore 4](https://github.com/musescore/MuseScore/blob/7688c005ad963ba09ee715aae53dbc7e8c9d5ef8/src/engraving/dom/keylist.cpp#L34-L47)
  uses events by time. That alone does not establish continuity.
  Require an earlier explicit ordinary key and a verified uninterrupted
  event history, with independent agreement from the other non-transposing
  quartet staves and the corresponding part. Reject missing support,
  ambiguous time, resets or conflicting changes. An explicit change
  takes precedence. Never guess C major, carry a local accidental or infer
  the key from pitches. Keep the original meter and window conditions.

**Controls and decision.** Use invented cases before relying on each
rule. Require a supported display alias and rejection of a false rest
marker or shifted movement, a valid spelling and rejection of `Op. 1`
versus `Op. 10` and altered tonic, explicit carry and rejection of an
unobserved prior state, changed key or conflicting part. Include a
secondary hold and a case needing two changes. Independently confirm
every proposed clearance against the bound source. Stop on a false
acceptance or broken binding.

Compute the eight subsets of M, W and K against the same baseline.
Keep work links and exclusion propagation; fix common work groups using
the full cleared union, including interval and duration checks. Report
any regrouping separately from the historical replay. Use the same
[window and image checks](#what-one-example-means) and
[frozen sampling](#falsification-and-reporting) in each condition.
Freeze all rosters before inspecting new images. Distinguish changed
representatives and panel displacement from additional supported works.
Identical inputs may reuse a verified reading only with identical
content, full rendering and checking bindings; never count repeats as
independent. Each answer belongs only to its own new engraving.

In #2571 report file, movement and window losses by reason, overlap
and joint-only effects, retained, gained and lost groups by contrast,
unknowns and failures on both sides and leave-one-group-out support.
Separate source eligibility from verified image pairs. State which
change warrants more work and what evidence is still missing. Preserve
private evidence and failures; publish only independently reviewed,
privacy-checked aggregates. No training or real-page benefit claim.

### Sources and isolation

- Use only locally staged inputs named by the applicable grant. In #2554
  the [OpenScore Lieder v3.0.0](comparison-protocol.md#openscore-lieder-sample)
  input was the score **before** piano extraction, including the sung
  part. This is not an input to #2558. For Mutopia require the exact edition,
  source revision and explicit public-domain evidence for the contribution,
  not just the work.
  A PDF or MIDI file alone cannot label a passage. Report missing sources
  as unavailable; never fetch substitutes or pool a one-source result
  into a two-source claim.
- Before inspection, freeze a private manifest with the clean code
  revision and tree, environment and tool hashes, input roots and archive
  digests, exclusion bindings, sampling and grouping rules, extraction
  rules, rendering settings, controls and stop conditions. At intake bind
  each item, its identity, hashes, rights evidence and rejection or use.
  The original Lieder check required the [archive pin](../src/sheet_music_omr/harness/downloads.py)
  and original download evidence. Reject duplicate or unsafe entries.
  Keep original bytes read-only. Mark each source and derivative
  `rights_variant=permissive` only after verifying its rights. Store
  diagnostic pairs separately, never in a training or evaluation manifest.
- For this intake only, apply the [metadata-only exclusion procedure](#identify-works-before-generating-variants)
  of step 2 for fresh PDMX, using the same two frozen inputs and checks.
  Isolate it from rendering. Never follow status locators. Before passage
  extraction check per-item rights, batch IDs, raw and extracted hashes,
  explicit composer and work title, alternate credits, titles, translations
  and catalogues. Reject matches and unresolved identities. An artist,
  instrument or repository name is not a composer. No other `TEST`
  access, `TRAIN_DEV` or use of protected evaluation examples. This
  exclusion check cannot establish independence from development music.
- Use a fresh private run outside every checkout, with a network-isolated,
  time-limited local CPU reader and read-only mounts. Treat source text as
  data. Parse only a declared subset of MuseScore XML or literal LilyPond
  notation with fully resolved local context. Reject unsafe paths, entities,
  external resources and ambiguous dependencies. Do not compile LilyPond,
  evaluate Scheme, run source macros, follow includes or launch a score
  editor. If a required value depends on them, keep it unsupported.
  Feed only newly serialized, allowlisted notes and settings to the
  installed isolated Verovio worker, never raw files or source strings.
  Preserve the [W9 safeguards](training-protocol.md#w9-recognition-and-model-evaluation-protocol)
  for existing ledgers, process cleanup, manifests and retained failures.
  Check guard digests before invoking helpers, including during cleanup.
  Time out each source reader and renderer job after 300 seconds and
  limit each rendering to one page. On timeout kill the process tree;
  verify termination before removing owned scratch. Log actual
  versions, font and rasterizer digests, settings, times and dispositions.
  No GPU, model, installation, acquisition or external transfer during
  any offline phase.

### What one example means

1. **Group the works.** Inventory each authorized source separately.
   Group matching works across all inputs to the study; keep duplicates,
   alternate editions, arrangements and transpositions together. Use
   identities and note/interval and duration comparisons; record suspected
   overlaps, prior use and unknown exposure. Keep existing partitions
   and holds intact. Exclude uncertain links and known held works; use
   only permitted provenance, not evaluation data. Never claim an unseen
   split. Freeze groups, candidate windows and reasons before image checks.
2. **Choose the staff.** Take a contiguous two-quarter span, on beat
   boundaries within one bar, of a single non-transposing voice on an
   ordinary five-line staff. Require an established clef, spelled positions,
   explicit written values or unambiguous inherited values and no missing
   context. Take four eighths or two eighths and a quarter at either
   end. Require undotted notes without alterations, tuplets, grace notes,
   chords, rests, ties, ottavas or cross-boundary connections. Record the
   declared part or voice role; an unknown role is not evidence of another
   instrument. Preserve the source locator, voice, onset, durations, beam
   instructions and exclusions. Independently check these facts against
   the bound source; do not derive them from the renderer's export.
3. **Freeze a new study, not a transcription of the full page.** Set just
   those notes on one staff in 2/4 with the same clef. Record the deliberate
   changes: new bar and layout, no other parts, lyrics or expressive marks.
   Never assert these were absent from the original. Reject an extraction
   that changes the intended positions, timing or membership. Do not invent
   a companion staff or submit a partial Text Score 2 document.
4. **Make the contrast explicit.** For four eighths use one group of four
   versus two pairs. For a quarter followed by two joined eighths, put
   the quarter last in the counterpart, keeping the pitches in order;
   reverse the operation for the opposite source rhythm. Mark the latter
   as a rhythm **and** grouping change. Retain an applicable original
   pattern as one side. If the source grouping is automatic or different,
   label both explicit groupings as controlled variants. Missing beam
   instructions are not evidence of a printed break. Do not replace a
   failed variant with an easier one.
5. **Bind the answer.** Record the ordered attacks. For each, give its
   integer line/space step from the bottom line (zero, positive upward)
   and written length in eighths. Name a primary join by the ordered pair
   of adjacent attack ordinals it connects, not by pitch, x coordinate or
   beam count. Verify both endpoints and every eligible break. Compare
   positions, lengths and joins separately and jointly, including attack
   count and order. [Layer 1](evaluation-protocol.md#normalization-and-mask-layers)
   intentionally ignores beams. It cannot certify this result. See the
   [bounded example](models/README.md#staff-evidence-which-notes-are-joined).

### Falsification and reporting

For each source and contrast, select a documented non-piano part. Take
one eligible window per work group: first by member key, then by written
bar ordinal, onset, part, staff and voice ordinal. Order groups by SHA-256
of the concatenated, byte-sorted member keys, breaking ties by the key
list. Encode each key as collection, version and member path, each a UTF-8
string prefixed by its four-byte big-endian byte length. Use the first
twelve groups per source and contrast or all if fewer. This panel checks
feasibility, not prevalence or a minimum for training.
Retain the original roster and count a shared work once in any union.

Use identical engraving settings within a pair. Bind each side to its
own input, page, actual staff and bar geometry, crop and final raster.
Check event order, values and beam endpoints against native output and
painted glyphs. On the actual raster, record a separate reading by a local
reviewer or deterministic pixel check of head positions, written durations
and joins **before** revealing the intended answer or counterpart.
Do not supply coordinates, expected groupings, file identity or a choice
between just two alternatives. Record how the reading was made, any prior
exposure and unreadable evidence. The intended
answer and its appearance must agree, including unchanged material. A
round trip, nonempty box or mark count is insufficient.

Require full coverage and positive evidence of each join or clear separation,
including the corresponding flag or beam endings. Record a contradiction
as a failure and incomplete evidence as unknown, never a negative
target. Hold both sides if either is not verified. Before relying on a check,
require it to accept a verified break and reject a missing head, obscured
join, exchanged endpoints with equal counts, swapped reference and identical
input with conflicting targets. Stop and quarantine dependent results on a
false acceptance, broken binding, uncertain provenance, isolation failure,
unexpected overlap after screening or inability to verify cleanup.

Report the funnel by source, part type and contrast: attempted files,
distinct work groups, failures by reason and pairs with both sides,
one side or neither side verified. Separately count pairs with unknown
evidence and report their overlap. Separate source extraction from engraving,
image evidence and reading disagreements. Include unsupported windows and
the effects of dropping each contributing work. If only one family supplies
a result, describe a witness, not general support. If one source is missing
or a contrast has no verified pairs, identify the missing evidence before
proposing a larger study. Otherwise compare the additional musical contexts
against the cost of checking them. Keep detailed receipts and pictures
local. Publish only independently reviewed, [privacy-checked](requirements.md#omr-req-015-privacy-and-fixture-provenance)
aggregates in the applicable work carrier. A learning comparison requires
a separate decision.
