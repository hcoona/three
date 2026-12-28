# Sheet Music Recognition Agent Handoff

## Authority and purpose

Read this page and the [project instructions](../AGENTS.md) before changing
the project or operating its harnesses, including when planning or resuming
a run outside the repository. The
[project portal](../README.md) owns purpose, CLI usage, and top-level record
routing; [`record-system.md`](../../../../../docs/governance/record-system.md#work-authorization-and-concurrency)
and [`docs/delivery-wave.md`](../../../../../docs/delivery-wave.md) govern work
authorization ([Issue #686](https://github.com/hcoona/three/issues/686) covers
design and planning, while the W1 `#1488`, W2/W3 `#1489`/`#1490`, W4/W5
`#1491`/`#1497`, W6 CPU Slice A `#1766`/`#1769`, W6 GPU Slice B `#1906`/`#1498`,
W7 `TRAIN_DEV` / `#1986` `#2047`/`#2056`, and W8 CUDA flywheel / `W8-pilot-final`
`#2139`/`#1500` execution Wave grants are retired on completion).

Routine credential-free local development and debugging (`pytest`, `ruff`,
`pyrefly`, `harness view` on scratch runs, and repository/synthetic-fixture
`pilot` or smoke runs in out-of-worktree temporary directories without network
downloads or private-gold access) run freely without `main`-merge preconditions
or attempt quotas
([project namespaces](../../../../../docs/governance/record-system.md#project-namespaces)).
Any external package/model/corpus download, campaign synthetic rendering,
campaign GPU training, or private-gold execution outside active Wave bounds
requires its own accepted `Delivery Wave` entry and protocol on `main`.

For local CPU or serverless Spot development, check the separate Wave and
[backend protocol](training-protocol.md#w9c-development-backends) on `main`
before acting. Confirm the target and reconcile the sole controller's
reservations before any new Azure work. A no-data check still costs money.
A restored archive or a prior job ID cannot authorize a retry. Keep the
original local RTX 4090 route separate.

## Change routing

When resuming OMR, start with the
[current recognition priority](recognition-design.md#improve-recognition-before-optimizing-review).
For data selection, synthetic examples, training, scoring or a disputed
reading, first apply [the image and reference decision](recognition-design.md#choose-the-reference-for-the-image).
For synthetic annotation choices, [vary marks within an edition](recognition-design.md#vary-marks-within-an-edition).
For a beat unit or chord member, [compare single edits on the same music](recognition-design.md#compare-single-edits-on-the-same-music).
For a repeated lower part, [test where a second voice enters and leaves](recognition-design.md#test-where-a-second-voice-enters-and-leaves)
and [challenge head and stem shortcuts](../README.md#vary-a-second-voice).
For [synthetic training](training-protocol.md#train-on-matched-piano-practice),
start with the [separate fitting and reading sets](synthetic-protocol.md#compose-the-training-and-reading-sets).
Trust applicable recorded results; check new assumptions rather than
requiring historical replay. A frozen reader check is not a prerequisite.
For the two trained synthetic readers, use the separate [ordinary reading
follow-up](training-protocol.md#check-ordinary-piano-reading-after-training)
on [new pieces](synthetic-protocol.md#write-new-pieces-for-a-follow-up).
For [written octaves](training-protocol.md#learn-the-written-octave), reuse
the verified **fit**, not old questions. Check [both heights](synthetic-protocol.md#pair-written-octaves)
and distinguish the written pitch from an octave-shift direction.
For [varying practice across passes](training-protocol.md#vary-the-print-across-practice-passes),
check [both edits together](synthetic-protocol.md#cross-chord-and-rhythm-edits).
Compare the two new fits with each other. The earlier synthetic fit is
a separate reference, not a matched control or starting point.
For the [one mixed-meter printing revision](training-protocol.md#recheck-one-printing-before-fitting),
check the original freeze, deadline and consumption record before acting.
It is not a standing retry rule.
For [joint chord practice](training-protocol.md#learn-a-chord-and-its-incoming-tie-together),
check [the three cues at the same chord](synthetic-protocol.md#cross-three-cues-at-a-chord).
A tied lower member does not make the upper member a continuation.
For the separate [upper-member follow-up](training-protocol.md#read-a-tie-into-the-upper-member),
check [which pitch continues](synthetic-protocol.md#switch-the-anticipated-member)
on entirely new music. Do not extend an earlier panel.
For [fresh practice on both members](training-protocol.md#practice-both-members-in-the-same-music),
[vary the background between works](synthetic-protocol.md#cross-member-and-tie-within-a-work)
but test the presence and absence of a tie to each member on the same music.
For the earlier programmatically written development pages, see the separate
[offline exercise procedure](synthetic-protocol.md#offline-piano-exercise-check)
and [known-position comparison](synthetic-protocol.md#compare-original-and-resampled-inputs-at-known-positions).
For a frozen reader, start with the
[metadata check](training-protocol.md#check-the-frozen-piano-reader-before-opening-any-exercises),
not the pages or model. The exercises are not unseen works.
[File recovery](training-protocol.md#recover-one-frozen-reader-without-loading-it)
is separate and does not permit loading. For [CPU readiness](training-protocol.md#check-cpu-readiness-without-opening-the-piano-exercises),
check installed software first. Keep any separately approved preparation
away from private inputs. Readiness is not permission to open the panel.
For [paired first readings](training-protocol.md#read-both-printed-versions),
choose one backend before opening the panel. Check the active Wave and
[private inference boundary](requirements.md#additional-w9c-development-backends);
neither a cloud budget nor local readiness authorizes a transfer.
Before planning a recognition comparison or expanding a diagnostic, use the
[experiment decision questions](recognition-design.md#how-to-choose-the-next-experiment).
Check the [W9 requirements](requirements.md#omr-req-034-w9-recognition-and-model-evaluation),
[W9 protocol](training-protocol.md#w9-recognition-and-model-evaluation-protocol)
and, for paired data, the [W9c qualification](synthetic-protocol.md#w9c-paired-score-and-image-qualification)
and [comparison](training-protocol.md#w9c-matched-data-comparisons) together.
Follow the [workstation handoff](https://github.com/hcoona/three/issues/686#issuecomment-7979661162)
to the last applicable result and stop decision in the owning Issue.
Record successes, regressions and stops there, including what would justify
another attempt. For the known-position comparison, frozen reader check
(including CPU preparation, readiness and paired first readings), file
recovery, the [joint chord comparison](training-protocol.md#learn-a-chord-and-its-incoming-tie-together)
its [upper-member follow-up](training-protocol.md#read-a-tie-into-the-upper-member)
and [fresh practice on both members](training-protocol.md#practice-both-members-in-the-same-music),
keep **all** evidence, results and failures, including aggregates,
private for local review instead of posting them to Issues.
Public discussion covers only the method and authorization status.
The historical handoff below does not authorize another run.

Read the union of applicable rows below, and apply
[shared engineering guidance](../../../../../.github/skills/engineering-guidance/SKILL.md)
for architecture, abstraction, security/recovery, or test-strategy decisions:

| Change                                                               | Read                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Text Score 2 lexical rules, grammar, or canonical form               | [Text Score 2 format](text-format.md) ([Lexical rules](text-format.md#lexical-rules-and-preprocessing), [Grammar](text-format.md#grammar), [Canonical form](text-format.md#canonical-form)); [OMR-REQ-005](requirements.md#omr-req-005-canonical-form); `lexical.py`, `parser.py`, `writer.py`, `tests/test_documents.py`, `tests/test_lexical.py`                                                                                                                                                                                                                  |
| Semantic validation, carry state, or system assembly                 | [Text Score 2 format](text-format.md) ([Semantics](text-format.md#semantics), [Carry state and assembly](text-format.md#carry-state-and-assembly)); [OMR-REQ-004 through OMR-REQ-007](requirements.md#representation-invariants); `semantics.py`, `carry.py`, `assembly.py`, `relations.py`, `timeline.py`, `review.py`                                                                                                                                                                                                                                             |
| Forward or reverse MusicXML conversion                               | [Text Score 2 format](text-format.md) ([Transcription rules](text-format.md#transcription-rules), [Category encodings](text-format.md#category-encodings), [Layout, unsupported content and open points](text-format.md#layout-unsupported-content-and-open-points)); [OMR-REQ-008](requirements.md#omr-req-008-forward-and-reverse-conversion), [Unsupported content](requirements.md#unsupported-content); `musicxml_forward.py`, `musicxml_reverse.py`, `musicxml_tree.py`, `musicxml_events.py`, `beams.py`, `pitches.py`, `measures.py`                        |
| Round-trip comparator, pairing rules, or supplementary checks        | [Comparison protocol](comparison-protocol.md) ([Comparison instrument](comparison-protocol.md#comparison-instrument), [Category assignment](comparison-protocol.md#category-assignment), [Calibration](comparison-protocol.md#calibration), [Layout-fidelity score](comparison-protocol.md#layout-fidelity-score)); [OMR-REQ-009](requirements.md#omr-req-009-comparison-protocol); `comparison.py`, `supplementary.py`, `tests/test_comparison.py`                                                                                                                 |
| Corpus screening, MuseScore isolation, runner, or reporting          | [Comparison protocol](comparison-protocol.md) ([Tools and environment](comparison-protocol.md#tools-and-environment), [Inputs and score identities](comparison-protocol.md#inputs-and-score-identities), [Execution and bounds](comparison-protocol.md#execution-and-bounds), [Stop conditions](comparison-protocol.md#stop-conditions), [Evidence, publication and cleanup](comparison-protocol.md#evidence-publication-and-cleanup)); [OMR-REQ-015](requirements.md#omr-req-015-privacy-and-fixture-provenance); `src/sheet_music_omr/harness/`                   |
| Acceptance claims, ABC capability mapping, or tokenizer counts       | [Acceptance](requirements.md#acceptance), [Evidence and boundaries](requirements.md#evidence-and-boundaries), [Validation basis](requirements.md#validation-basis); [research-evidence review](../../../../../.github/skills/research-evidence-review/SKILL.md)                                                                                                                                                                                                                                                                                                     |
| Real-data alignment, overlay QA, system crops, or split rules        | [OMR-REQ-016 and OMR-REQ-017](requirements.md#real-data-splits-and-recognizer-evaluation), [Evaluation and real-data alignment protocol](evaluation-protocol.md) ([Real-data alignment, overlay QA and system crops](evaluation-protocol.md#real-data-alignment-overlay-qa-and-system-crops)); [OMR-REQ-015](requirements.md#omr-req-015-privacy-and-fixture-provenance); `src/sheet_music_omr/evaluation/alignment.py`, `tests/test_evaluation.py`                                                                                                                 |
| Recognizer scorer, Stage S0 baselines, touch log, or `copista`       | [OMR-REQ-018 through OMR-REQ-020](requirements.md#real-data-splits-and-recognizer-evaluation), [Evaluation and real-data alignment protocol](evaluation-protocol.md) ([Recognizer comparison and B-normalization](evaluation-protocol.md#recognizer-comparison-and-b-normalization), [Stage S0 baselines and isolated copista-28m execution](evaluation-protocol.md#stage-s0-baselines-and-isolated-copista-28m-execution), [Discrepancy and round-logging schema](evaluation-protocol.md#discrepancy-and-round-logging-schema)); `src/sheet_music_omr/evaluation/` |
| Shared notation across instruments and sources                       | [Quartet context](synthetic-protocol.md#quartet-context-comparisons), [OpenScore quartets](synthetic-protocol.md#openscore-quartet-snapshot), [Mutopia](synthetic-protocol.md#mutopia-snapshot), [source and image feasibility](synthetic-protocol.md#shared-staff-evidence), [beam decisions](models/README.md#staff-evidence-which-notes-are-joined), [OMR-REQ-021](requirements.md#omr-req-021-rights-segregated-symbolic-intake-and-test-exclusion)                                                                                                             |
| Synthetic data engine, Stage S3 proof, W5 detectors, or W5 assembly  | [OMR-REQ-021 through OMR-REQ-025](requirements.md#synthetic-training-data-engine-and-system-detection-benchmark), [Synthetic data and system-detection protocol](synthetic-protocol.md); [OMR-REQ-014 and OMR-REQ-015](requirements.md#evidence-and-boundaries); `src/sheet_music_omr/synthetic/`, `src/sheet_music_omr/evaluation/w5_detectors.py`, `tests/test_synthetic_intake_injector.py`, `tests/test_w5_and_degrade.py`, `tests/test_synthetic_ledgers_cli.py`                                                                                               |
| W6 bulk crop packaging, training stack, detector, or Slice B GPU run | [OMR-REQ-026 through OMR-REQ-031](requirements.md#pilot-dataset-packaging-clean-training-stack-and-per-system-baseline), [Training, bulk-packaging and page-detector protocol](training-protocol.md); [OMR-REQ-014 and OMR-REQ-015](requirements.md#evidence-and-boundaries); `src/sheet_music_omr/training/`, `src/sheet_music_omr/synthetic/`, `src/sheet_music_omr/evaluation/`, `tests/test_w6_packaging_ledgers_copista.py`, `tests/test_w6_models_decoding_calibration.py`, `tests/test_w6_slice_b.py`                                                        |
| W7 carry-decoupled decoding, second-reader alignment, or `#1986`     | [OMR-REQ-032](requirements.md#omr-req-032-segment-decoding-whole-edition-rebinding-and-lease-recovery), [W7 carry-decoupled `TRAIN_DEV` protocol](training-protocol.md#w7-carry-decoupled-segment-decoding-second-reader-alignment-and-train_dev-protocol), [OMR models](models/README.md); `src/sheet_music_omr/edition.py`, `src/sheet_music_omr/review.py`, `src/sheet_music_omr/assembly.py`, `src/sheet_music_omr/training/w7_ledgers.py`, `src/sheet_music_omr/training/w7_runner.py`, `tests/test_w7_route1_and_1986.py`                                     |
| W8 CUDA flywheel, salvage, implicit tuplets, or `W8-pilot-final`     | [OMR-REQ-033](requirements.md#omr-req-033-w8-cuda-flywheel-silver-gating-grpo-and-single-test-pass), [W8 GPU protocol](training-protocol.md#w8-cuda-flywheel-learning-curve-silver-gating-and-grpo-protocol); `src/sheet_music_omr/edition.py`, `src/sheet_music_omr/training/decoding.py`, `src/sheet_music_omr/training/slice_b_worker.py`, `src/sheet_music_omr/training/w8_ledgers.py`, `src/sheet_music_omr/training/w8_worker.py`, `src/sheet_music_omr/training/w8_runner.py`, `tests/test_w8_flywheel_grpo.py`                                              |
| Project records or navigation only                                   | [Project portal](../README.md), [record policy](../../../../../docs/governance/record-system.md), [record bindings](../../../../../docs/governance/record-families.yaml), [record-system review](../../../../../.github/skills/record-system-review/SKILL.md)                                                                                                                                                                                                                                                                                                       |

### Check the handoff without the previous conversation

When changing these routes, start at the repository root with this task:
“Continue OMR data preparation. A scan shows a fingering missing from
the score file. Which image could that file label?” The plan should
distinguish the original scan, a new engraving and a crop that lost the
digit. Check what would change if the work were excluded, and where a
later owner decision belongs.
A working link alone cannot catch a plan that pairs the wrong image.

For a local counterexample, use the [bounded model checks](models/README.md#reproduce-the-bounded-checks)
with `ReadingLaws`: the ordinary configuration checks `BlindPair`; the
deliberately false [ClippedWitness](models/ClippedWitness.cfg) should fail
on `StructurallyCertifiedInk`. Neither check reads a score collection or
establishes that a particular rendering is legible.

For a training proposal, ask: “A model now reads a missing chord tone but
still misses the fingering. What improved?” Distinguish partial progress
from a correct bar, a better alternative and a change to presentation.

### Local checks

Run local package checks from the repository root (always include `--group dev`
when invoking `sheet_music_omr.harness preflight` or `pilot`, which execute
`pytest` via `sys.executable`):

```shell
uv run --package sheet-music-omr --group dev pytest src/private/app/sheet-music-omr/tests
uv run ruff check src/private/app/sheet-music-omr
uv run ruff format --check src/private/app/sheet-music-omr
uv run pyrefly check src/private/app/sheet-music-omr
```

## Settled baselines, closed campaign ledgers and future-wave handoff

All completed formal baselines, stopped-run attributions, and review receipts
are retained in GitHub Issues, and their former Wave allowances ended on
retirement (ledger and run-directory retention follow
[External state, privacy and protocol execution boundaries](#external-state-privacy-and-protocol-execution-boundaries)):

- **W1 (`#1488`, accepted on `formal-5` at `9171f870`):** [triage method](https://github.com/hcoona/three/issues/1488#issuecomment-6721091552),
  [Round 2 screen review](https://github.com/hcoona/three/issues/1488#issuecomment-6721238428),
  [Phase 1 screen allowlist review](https://github.com/hcoona/three/issues/1488#issuecomment-7069648364),
  ABC 2.1 desk mappings
  ([base](https://github.com/hcoona/three/issues/1488#issuecomment-6639491389) /
  [review](https://github.com/hcoona/three/issues/1488#issuecomment-6642511739),
  [heading addendum](https://github.com/hcoona/three/issues/1488#issuecomment-6672103690),
  [Phase 1 addendum](https://github.com/hcoona/three/issues/1488#issuecomment-7058919271);
  earlier `xml2abc`/`abc2xml` probe in
  [`6614290511`](https://github.com/hcoona/three/issues/1488#issuecomment-6614290511)
  is a toolchain observation only, and pre-`#1608` local probes in
  [`6722886585`](https://github.com/hcoona/three/issues/1488#issuecomment-6722886585)
  / fixture pilot [`6728291229`](https://github.com/hcoona/three/issues/1488#issuecomment-6728291229)
  are non-formal), stopped `formal-1`–`formal-4` history
  ([`formal-2`](https://github.com/hcoona/three/issues/1488#issuecomment-6728507174) /
  [`6728532773`](https://github.com/hcoona/three/issues/1488#issuecomment-6728532773),
  workstation pause [`6729151812`](https://github.com/hcoona/three/issues/1488#issuecomment-6729151812) /
  resume [`7029347075`](https://github.com/hcoona/three/issues/1488#issuecomment-7029347075),
  `formal-3` selection [`7030522396`](https://github.com/hcoona/three/issues/1488#issuecomment-7030522396))
  and `F1` `GOV-011` `false positive` triage
  ([`6728641537`](https://github.com/hcoona/three/issues/1488#issuecomment-6728641537)),
  and accepted `formal-5` report
  ([PR #1716](https://github.com/hcoona/three/pull/1716), selection
  [`7075296838`](https://github.com/hcoona/three/issues/1488#issuecomment-7075296838),
  [`7083248609`](https://github.com/hcoona/three/issues/1488#issuecomment-7083248609),
  owner disposition [`7083509900`](https://github.com/hcoona/three/issues/1488#issuecomment-7083509900);
  one-time `gold-01` staged tie repair from [`7067355696`](https://github.com/hcoona/three/issues/1488#issuecomment-7067355696)
  / `#1705` is spent). Settled `download-ledger.json`: `2,350,276,855` bytes
  (pass `--prior-total 2350276855` with `--basis` if initializing a fresh
  authorized `DOWNLOADS` root).
- **W2 & W3 (`#1489` / `#1490`, accepted on `w2-s0-formal-3` at `385aa460`, grant retired in [PR #1751](https://github.com/hcoona/three/pull/1751)):**
  results and owner acceptance in
  [#1490 comment 7108804779](https://github.com/hcoona/three/issues/1490#issuecomment-7108804779)
  / [`7109703011`](https://github.com/hcoona/three/issues/1490#issuecomment-7109703011)
  and [#1489 comment 7108805391](https://github.com/hcoona/three/issues/1489#issuecomment-7108805391)
  / [`7109703768`](https://github.com/hcoona/three/issues/1489#issuecomment-7109703768).
  Settled `w2-download-ledger.json`: `480,830,451` bytes; `w2-touch-log.jsonl`:
  `6 / 6` S0 `TEST` touches (`S0_TEST_TOUCH_CAP` exhausted).
- **W4 Stage S3 & W5 (`#1491` / `#1493` / `#1497`, accepted at `abef2253`, grant retired in [PR #1762](https://github.com/hcoona/three/pull/1762)):**
  results and owner acceptance in
  [#1491 comment 7130836402](https://github.com/hcoona/three/issues/1491#issuecomment-7130836402)
  / [`7138762309`](https://github.com/hcoona/three/issues/1491#issuecomment-7138762309)
  and [#1497 comment 7130837035](https://github.com/hcoona/three/issues/1497#issuecomment-7130837035)
  / [`7138763006`](https://github.com/hcoona/three/issues/1497#issuecomment-7138763006).
  Settled `w4-w5-download-ledger.json`: `341,067,483` bytes (`204` entries);
  `w4-w5-run-ledger.jsonl`: `1,215` settled pages, `1 / 20` `TRAIN_DEV` W5
  starts, and `1 / 1` locked `92`-page pass spent (`889,390,301` disk bytes).
- **W6 CPU Slice A (`#1498` / `#1491`, completed through `w6-slice-a-package-formal-6` at `bf1aedf4`, `#1766`/`#1769` grant retired):**
  non-formal fixture smoke `w6-slice-a-smoke-2` (`smoke-report.json`
  `116d2cca857af4082cb72363ee9123a19fe073b16ac51049288e3f14f67de907`),
  `TRAIN_DEV`-only per-system `copista-28m` baseline `w6-slice-a-copista-formal-2`
  at `01c5acce` (`copista-per-system-traindev.json`
  `fb804747aebc0e591fa04672e9f6361f6d06578834cb843e43c1795912a1ea74`, `0`
  `TEST` touches), base packaging `w6-slice-a-package-formal-4` at `e7250dca`
  (`w6-packaging.json`
  `260b461d20c7647415d60f9fb3f025fc33b290cf7a92ef7c4d7db85bcc9f22c3`;
  [#1498 comment 7173082854](https://github.com/hcoona/three/issues/1498#issuecomment-7173082854),
  receipt [`7173281357`](https://github.com/hcoona/three/issues/1498#issuecomment-7173281357);
  [#1491 comment 7173083668](https://github.com/hcoona/three/issues/1491#issuecomment-7173083668);
  [#686 comment 7173099158](https://github.com/hcoona/three/issues/686#issuecomment-7173099158)),
  and full-`27`-category `MuseScore Studio 4.7.7.261109195` supplement
  `w6-slice-a-package-formal-6` at `bf1aedf4` (`w6-packaging.json`
  `77b8c24212118c8707b164eae2e46b3c668400ff644b443d09bbb7c4c0be0331`,
  refreshed `w6-crops-20k/summary.json`
  `5ded55ce63fb1f2591529e65a5c605cffc77c4b4d770d4090a524db356e1e495` at
  `18,000` `synth_train` + `2,005` `synth_val` crops, and refreshed
  `w6-crops-50k/summary.json`
  `b0f3cf6ef51973e07c9aa8f4914b14f9d23d9ed392699207c10d8aaa0df2756f` at
  `45,004` `synth_train` + `5,001` `synth_val` crops; recorded in
  [#1498 comment 7185613521](https://github.com/hcoona/three/issues/1498#issuecomment-7185613521)
  with receipt [`7185614009`](https://github.com/hcoona/three/issues/1498#issuecomment-7185614009),
  [#1491 comment 7185614792](https://github.com/hcoona/three/issues/1491#issuecomment-7185614792),
  and [#686 comment 7185615455](https://github.com/hcoona/three/issues/686#issuecomment-7185615455)).
  Settled Slice A ledgers: `w6-slice-a-download-ledger.json` at `443,814,298`
  bytes across `108` entries (`SHA-256`
  `9a4c84f60f73155a4f5169f367e8a5ebca51cf5c0c2ab0758c6c7b37a6331711`),
  `w6-slice-a-run-ledger.jsonl` at `18,150` settled charged pages (`18,149`
  actual rendered pages plus `1` failed-start minimum charge) and `3 / 10`
  private-input `copista-28m` invocations (`SHA-256`
  `e2120f815812a8ac181fc671cef40af1446f2cc27688aa0244282d2c70dc9004`, `0`
  `TEST` touches), and `56,639,196,692` unique-inode bytes across
  `runs/w6-slice-a-*`.
- **W6 GPU Slice B (`#1498` accepted and closed / `#1491` on local RTX 4090 `24 GiB`, completed through `w6-slice-b-pilot-final-1` at `661eabea`, `#1906` grant retired):**
  empirical report in
  [#1498 comment 7250903040](https://github.com/hcoona/three/issues/1498#issuecomment-7250903040)
  with independent `research-evidence-review` receipt
  [`7250903346`](https://github.com/hcoona/three/issues/1498#issuecomment-7250903346),
  [#1491 comment 7250903588](https://github.com/hcoona/three/issues/1491#issuecomment-7250903588),
  [#686 comment 7250903863](https://github.com/hcoona/three/issues/686#issuecomment-7250903863),
  and owner acceptance / variance & no-retrain disposition in
  [#1498 comment 7252156153](https://github.com/hcoona/three/issues/1498#issuecomment-7252156153).
  Key artifact `SHA-256` digests: `pilot-final-preregistration.json`
  `521a776483129966cd0eb5f32867a3ac0688b71560a3e13f721121eefdfed2af`,
  `production-calibrator.json`
  `69905da5309990e163a10e59ccac844dd0a96ec824b6aba1e10d44127135e9ac`,
  `replay-ablation.json`
  `5c2089768fd85ca2fbb17eb6ecf61d9518616c8646b17822f40efcc01a955d3f`, and
  `w6-pilot-final.json`
  `b5f9cc3351487b0a46bdc8808207e6a374bd391ad4c0d3d0d699843ee093a982`. Settled
  Slice B ledgers: `w6-slice-b-download-ledger.json` at `22,944,716,843 /
60,000,000,000` bytes across `32` entries (`SHA-256`
  `2e5d03f6fe08a62f201a8f2c5d67f9791ea07186f2d7b1c912c636d485b6931d`),
  `w6-slice-b-run-ledger.jsonl` (`115` lines, `SHA-256`
  `c63692c184cb6b2286b991ade9caab12ab0294162a978e9c9d2619e463274945`) at
  `28 / 40` `train_gpu` starts (`27` completed, `1` failed pre-`#2012` OOM),
  `28 / 30` `eval_traindev` starts (`27` completed, `1` failed pre-`#1946`
  worker import), `1 / 1` `pilot_final_test` pass (`100%` spent), `0 / 5,000`
  `render_diag` pages (`1,334` evaluation pages charged separately), and
  `2,779,718,291 / 150,000,000,000` bytes across Slice B run directories, plus
  `w2-touch-log.jsonl` (`7` lines, `SHA-256`
  `f62dbb305e66598fc38bd01568af28d7e164703e227c0dc5c386bd3216bfacbf`) at
  `1 / 3` cumulative pilot `TEST` touches (`2 / 3` retained).
- **W7 carry-decoupled `TRAIN_DEV` evaluation & `#1986` formal-contract closure (`#1499` open on `w7-traindev-formal-4` at `d706babc`; `#1986` closed via `tests/test_w7_route1_and_1986.py` fixture verification + `TRAIN_DEV` runtime observations, with `Pilot.Issue`/`Pilot.Recover` uninvoked on this `0`-`TEST`-touch run; `#2047`/`#2056` grant retired):**
  plan in
  [#686 comment 7252157458](https://github.com/hcoona/three/issues/686#issuecomment-7252157458)
  ([#1499 comment 7252157105](https://github.com/hcoona/three/issues/1499#issuecomment-7252157105),
  [#1986 comment 7252156849](https://github.com/hcoona/three/issues/1986#issuecomment-7252156849)),
  protocol in
  [W7 carry-decoupled `TRAIN_DEV` protocol](training-protocol.md#w7-carry-decoupled-segment-decoding-second-reader-alignment-and-train_dev-protocol),
  implementation in `#2055`, `#2058`, `#2067` and `#2130`, and verified
  empirical/closure reports in
  [#1499 comment 7279545287](https://github.com/hcoona/three/issues/1499#issuecomment-7279545287)
  with independent `research-evidence-review` receipt
  [`7279546044`](https://github.com/hcoona/three/issues/1499#issuecomment-7279546044),
  [#1986 comment 7279546825](https://github.com/hcoona/three/issues/1986#issuecomment-7279546825)
  with receipt [`7279547706`](https://github.com/hcoona/three/issues/1986#issuecomment-7279547706),
  and [#686 comment 7279549984](https://github.com/hcoona/three/issues/686#issuecomment-7279549984).
  Key artifact `SHA-256` digests: `w7-traindev-eval.json`
  `edb7880e1752e65965158011591b58f08d309094c8188b6dd3a34ec1c949db39`
  (`frozen_flags_before_reveal_sha256`
  `bd85a2ef7d15260773737115d291da28ffec98f6fa12f6faee783757e9ede446`),
  `environment.json`
  `958889c9802070dcbbcb48dadbc435a7590d3ada3b6318cb1cf136744c5eed26`,
  `w7-sidecar.jsonl`
  `1313521b78c4e3b761d8d43a06bfc22fe33197bb434ea11ee6dc72b4ecf9b9a9`, and
  `discrepancy-log.jsonl`
  `97e9c4a7f69d20d74569d0b7083c9d81e2cb053ee43498ab18ecba8524c4c300`. Settled
  W7 ledger `w7-traindev-run-ledger.jsonl` (`8` lines, `SHA-256`
  `1dc0788a5bee219aca246110a94833806de6ffa92f7800e2084e850ce7748f36`) recorded
  `4 / 15` private `TRAIN_DEV` starts (`1` completed, `3` failed during bring-up),
  `4,292,793 / 20,000,000,000` retained disk bytes, and `0` `TEST` touches
  (`w2-touch-log.jsonl` preserved bit-identical at `f62dbb30...`, `2 / 3` pilot
  touches remaining).
- **W8 CUDA flywheel, measure salvage & `W8-pilot-final` (`#1500` / `#1499` on local RTX 4090 `24 GiB`, completed through `w8-pilot-final-1` at `6ed9ce1d`, `#2139` grant retired):**
  protocol in
  [W8 GPU protocol](training-protocol.md#w8-cuda-flywheel-learning-curve-silver-gating-and-grpo-protocol),
  implementation in `#2141`, `#2151`, `#2152`, `#2243`, `#2247`, `#2249`, `#2259`
  and `#2275`,
  and verified empirical reports in
  [#1500 comment 7421824699](https://github.com/hcoona/three/issues/1500#issuecomment-7421824699)
  with independent `research-evidence-review` & `scan-public-report` receipt
  [`7421832483`](https://github.com/hcoona/three/issues/1500#issuecomment-7421832483),
  [#1499 comment 7421825620](https://github.com/hcoona/three/issues/1499#issuecomment-7421825620),
  and
  [#686 comment 7421826501](https://github.com/hcoona/three/issues/686#issuecomment-7421826501).
  Key artifact `SHA-256` digests: `w8-eval-100pct-silver-salvage-formal-5`
  `w8-traindev-eval.json`
  `8b2675e7658fc20e5d22b83faf44d5ab5bbaa2dc349c55d7683076abc0c59add`,
  `w8-fw-100pct-silver-prod-formal-1` `flywheel-summary.json`
  `25701d971b09643f5ce609c583e91837b7c6257d236b759a5931f853353c4da3`,
  `w8-pilot-final-preregistration.json`
  `096f9b32d2838cfef44c8522b54f2337cc4efe23cf643d78a57a10f270496400`, and
  `w8-pilot-final-1` `w8-pilot-final-public.json`
  `66d77049b58f068b208d3df0628832e32cd94d772d054649d4afb3ff478a6f95`
  (`frozen_flags_before_reveal_sha256`
  `8ddfef707ae868b01f8e3de95ceb3b3645c553efd23342ae5c515c9eea7f661c`). Settled
  W8 ledgers: `w8-download-ledger.json` (`6` entries, `1,798,658 /
5,000,000,000` bytes, `SHA-256`
  `faf3c176c49208ae1e417773afbd5066fbeb5f3f389c9a2de6a9255f0a62b783`),
  `w8-run-ledger.jsonl` (`78` lines, `0` unsettled, `SHA-256`
  `31010cf715e034704405e725d6b43c9a9b7753ddef23257f9f7cc5c4b5d602d8`) at
  `2 / 5` `setup_venv` (`1` failed pre-`47caaef7`), `19 / 40` `train_gpu_w8`
  (`19` completed), `17 / 35` `eval_traindev_w8` (`15` completed, `2` failed
  pre-`f299db54`), `1 / 1` `pilot_test` (`w8-pilot-final-1` completed), and
  `1,227,768,044 / 60,000,000,000` retained disk bytes across `runs/w8-*`, plus
  `w2-touch-log.jsonl` (`8` lines, `SHA-256`
  `f87b4bfaa1644bf36c6bf5b0723626d858a0567a87e9c4a6814a6eda62d3eab6`) at
  `2 / 5` cumulative pilot `TEST` touches (`3 / 5` retained).
- **Future-wave (`W9+`) handoff notes:** `W8-pilot-final` lifted frozen-`TEST`
  `Arm A` valid blind systems to `80 / 107` (`74.77%`, `0` `upstream_carry_gap`)
  and zero-error Layer-1 measures to `108 / 432` (`25.00%`, `0.7500` error rate
  vs. `W6-pilot-final` `0.9514`), and surpassed Stage S0 `copista-28m` on
  `20%` second-reader recall (`0.2374` `Arm A` / `0.2222` routed vs. `0.1970`),
  but both standalone accuracy (`agent-build-01` `0.4583`) and second-reader
  recall (`>= 0.50` `@ <= 20%` W7 GO bar) remain open. Candidate next steps
  (`3` cumulative pilot `TEST` touches remain under `OMR-REQ-019`): replacing
  `Arm B` (`MonkeyOCRv2-S`, `1.0000` L1) with a second distinct full-vocabulary
  `text-score/2` backbone (`Qwen3-VL-2B` / `PaddleOCR-VL`) fine-tuned on real
  data, targeting remaining `duration_invalid` (`18 / 107` `TEST`, `28 / 318`
  `TRAIN_DEV`) and `parse_invalid` (`7 / 107` `TEST`, `25 / 318` `TRAIN_DEV`)
  crops, and integrating `?(R)` measure-level review markers into the
  interactive review workflow; any external download, campaign training/eval,
  or frozen-`TEST` touch requires its own accepted
  [`docs/delivery-wave.md`](../../../../../docs/delivery-wave.md) entry on
  `main`.

## External state, privacy and protocol execution boundaries

- **Out-of-worktree state & ledger preservation:** Keep `RUN` and `DOWNLOADS`
  outside every Git worktree (`harness/records.py:check_outside_repository`),
  and follow the ledger and run-directory retention rules in the owning
  protocols ([comparison](comparison-protocol.md),
  [evaluation](evaluation-protocol.md), [synthetic](synthetic-protocol.md), and
  [training](training-protocol.md)).
- **Privacy (`OMR-REQ-015`):** Access private gold inputs locally and read-only,
  confine `RUN/gold/mapping.json` to external run state, and never commit, log,
  or publish private paths, piece/book identities, or score content (report only
  aggregate counts and anonymized batch numbers, verified by `privacy.scan`).
- **Clean baselines & owning protocols:** Branch from clean `origin/main` (do
  not stage superseded `experiments/abc_roundtrip/` or `TextScore2.csproj`
  worktree prototypes). Execute Wave-authorized formal runs strictly under the
  preconditions, preflight/code-tree bindings, and stop rules in the owning
  protocol ([comparison](comparison-protocol.md),
  [evaluation](evaluation-protocol.md), [synthetic](synthetic-protocol.md), or
  [training](training-protocol.md)).
