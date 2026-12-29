# Sheet Music Recognition

This project defines how photographed pages of printed piano music become
editable notation. A recognizer reads one printed grand-staff system at a time
into text, and deterministic tools validate, assemble and convert that text to
MusicXML. The records here define the text representation and the evidence its
tools must meet.

For experiment design, start with [making vs. checking a draft](docs/recognition-design.md#start-with-two-different-jobs)
and [choosing a reference for an image](docs/recognition-design.md#choose-the-reference-for-the-image).
Agents starting or resuming work: follow the [project instructions](AGENTS.md).

**Current state:** experimental; W1 text representation
([Issue #1488](https://github.com/hcoona/three/issues/1488)) is accepted and
closed on `formal-5` (`main` commit `9171f870684a37e0ca5a526387ea69d92e740882`;
results in
[#1488 comment 7083248609](https://github.com/hcoona/three/issues/1488#issuecomment-7083248609),
owner acceptance disposition in
[#1488 comment 7083509900](https://github.com/hcoona/three/issues/1488#issuecomment-7083509900)).
A Python package parses Text Score 2 documents, validates their grammar and
semantics, reports each error with its rule class and location, lists review
markers, writes canonical text, derives the carry-out state of a system
document and assembles system documents into one score. A forward converter
turns a valid assembled score without review markers into MusicXML 4.0, and a
reverse converter turns a MusicXML piano part on two staves back into a valid
assembled score. A round-trip comparison instrument and execution harness run
the [comparison protocol](docs/comparison-protocol.md) and the auxiliary
protocols in the [validation basis](docs/requirements.md#validation-basis).
On `formal-5` (`MuseScore Studio 4.7.7.261109195`), the accepted private gold
cohort (with `gold-01` evaluated on the one-time owner-authorized staged
tie-endpoint repair of [PR #1705](https://github.com/hcoona/three/pull/1705)
and the original private repository and remaining `22` gold pieces kept
read-only; see [Agent handoff](docs/agent-handoff.md)) met `OMR-REQ-010` at
`100.0000%` (`30,716 / 30,716`, `0` counted differences, `23 / 23` import
checks passed, `23 / 23` text-space consistent, `87.8583%` layout fidelity) and
`23 / 23` equal system-assembly pieces (`493` systems), all four public corpus
gating pools met `OMR-REQ-011` (`pdmx-x` `99.6360%`, `pdmx-rx` `93.8568%` raw
and `99.6995%` across the `197` files not solely corrupted by upstream
MuseScore 4.7.7 export defects, `lieder-x` `99.8140%`, `lieder-rx` `99.8435%`),
the frozen `OMR-REQ-012` replay reproduced `327 / 327` deduplicated loci (`356`
raw entries, `0` failed), and `Qwen3-VL-2B-Instruct` tokenizer counts were
recorded alongside the completed ABC 2.1 capability mapping. With W1's
[Delivery Wave](../../../../docs/delivery-wave.md) entry retired on acceptance,
[PR #1734](https://github.com/hcoona/three/pull/1734) authorized W2
([Issue #1489](https://github.com/hcoona/three/issues/1489)) and W3
([Issue #1490](https://github.com/hcoona/three/issues/1490)) alongside design
and planning under [Issue #686](https://github.com/hcoona/three/issues/686),
and the [evaluation and real-data alignment protocol](docs/evaluation-protocol.md)
defines the W3 real-data split/alignment schema and W2 Stage S0 baseline
protocol (`#1739`, implemented in `#1746`–`#1749`). W2
([Issue #1489](https://github.com/hcoona/three/issues/1489)) and W3
([Issue #1490](https://github.com/hcoona/three/issues/1490)) are accepted and
closed on `w2-s0-formal-3` (`main` commit
`385aa460d2f7634696799ecae5c4961c8709ca6d`; runtime observations in
[#1490 comment 7108804779](https://github.com/hcoona/three/issues/1490#issuecomment-7108804779)
and
[#1489 comment 7108805391](https://github.com/hcoona/three/issues/1489#issuecomment-7108805391),
owner acceptance dispositions in
[#1490 comment 7109703011](https://github.com/hcoona/three/issues/1490#issuecomment-7109703011)
and
[#1489 comment 7109703768](https://github.com/hcoona/three/issues/1489#issuecomment-7109703768)):
W3 completed the unified
`23`-piece alignment/split manifest (`7`-piece `TEST` `432` measures / `111`
printed systems vs. `16`-piece `TRAIN_DEV` `1,601` measures / `323` printed
systems), `92 / 92` page overlay approvals (`434` `14.0 px` normalized system
crops), and `23 / 23` zero-difference printed-system `Text Score 2` slice
round-trips on the tested pieces, while W2 recorded fail-closed end-to-end Stage S0 drafter and blind
second-reader baselines (`TEST` Layer-1 `A`-error rate `0.458333` for
`agent-build-01` vs. `0.979167` for stock `copista-28m@44464d1` where `20 / 23`
`TEST` page outputs failed validation and were scored fail-closed, ratio
`2.136364`, `95%` CI `1.651282..2.835939`; `TRAIN_DEV` `0.463460` vs.
`0.896315` where `49 / 69` `TRAIN_DEV` page outputs failed validation and were
scored fail-closed, ratio `1.933962`), the `225`-row `T01` review-pass model
re-fit, and `4,070` schema-validated `omr-discrepancy-log-v1` records (`6 / 6`
S0 `TEST` touches spent, `480,830,451 / 10,000,000,000` download bytes). Under
[PR #1752](https://github.com/hcoona/three/pull/1752) and the
[synthetic data and system-detection protocol](docs/synthetic-protocol.md)
([PR #1755](https://github.com/hcoona/three/pull/1755), implemented in `#1757`,
`#1760` and `#1761`), the W4a–W4d synthetic
engine & Stage S3 proof
([Issue #1491](https://github.com/hcoona/three/issues/1491); W4a
[Issue #1493](https://github.com/hcoona/three/issues/1493) closed, `#1491` and
`#1494`–`#1496` retaining the deferred `20k`–`50k`-page bulk pilot and W6
ablation) and W5
([Issue #1497](https://github.com/hcoona/three/issues/1497), accepted and
closed) were accepted at `main` commit
`abef22536dbd82ca654fa7cd599204c4e59efd62` (runtime observations in
[#1491 comment 7130836402](https://github.com/hcoona/three/issues/1491#issuecomment-7130836402)
and
[#1497 comment 7130837035](https://github.com/hcoona/three/issues/1497#issuecomment-7130837035),
owner acceptance dispositions in
[#1491 comment 7138762309](https://github.com/hcoona/three/issues/1491#issuecomment-7138762309)
and
[#1497 comment 7138763006](https://github.com/hcoona/three/issues/1497#issuecomment-7138763006)):
W4a admitted `440` `permissive` piano scores (`380` `PDMX` + `60` `OpenScore
Lieder`, `14,907` measures, `0` `TEST` overlap), Stage S3 (`w4-w5-formal-2`)
evaluated `84` distinct round-trip scores per engine (`MuseScore Studio
4.7.7.261109195`: `37` passed / `47` dropped, `105` `Tier R` pages; `Verovio
6.4.1`: `54` passed / `30` dropped / `213` pre-excluded,
`disabled_categories = ['clef', 'cross_staff', 'grace', 'hairpin', 'ottava']`,
`141` `Tier R` pages, `50` verified overlay pages/engine, and `6 / 6`
sim-to-real crop descriptors enclosing the real `TRAIN_DEV` median on both
engines), and W5 (`w4-w5-formal-w5-traindev` and `w4-w5-formal-w5-locked92`)
recorded blind system-detection counts (`comb_dp_blind` on `TRAIN_DEV`:
`318 / 323 = 98.45%` exact 2-staff matches, `0` merged, `0` split/truncated,
and `4` ink-clipped matches driving `recommend_training = true` from
`TRAIN_DEV` alone; descriptive `TEST` geometry pass: `107 / 111 = 96.40%` exact
2-staff matches, `0` merged, `0` split/truncated, `3` ink-clipped;
`copisteria_front` `89 / 434` merged and `343 / 434` split/truncated; offline
`homr_cli` `92 / 92` `unscorable_page_frame`) and `16 / 16` (`323 / 323`
systems) zero-difference `TRAIN_DEV` slice assembly plus `5 / 5` fault-class
rejections (`341,067,483 / 15,000,000,000` download bytes, `889,390,301 /
50,000,000,000` proof disk bytes, `1,215 / 25,000` formal pages, `1 / 1` locked
`92`-page pass spent). Under the retired W6 CPU Slice A grant
([PR #1766](https://github.com/hcoona/three/pull/1766), amended in
[PR #1769](https://github.com/hcoona/three/pull/1769)) and the
[training, bulk-packaging and page-detector protocol](docs/training-protocol.md)
([PR #1770](https://github.com/hcoona/three/pull/1770), implemented in `#1775`,
`#1777`, `#1778`, `#1783`, `#1786`, `#1857` and `#1875`), W6 CPU Slice A
([Issue #1498](https://github.com/hcoona/three/issues/1498),
[Issue #1491](https://github.com/hcoona/three/issues/1491) / `#1494`–`#1496`)
completed its authorized execution runs and published readiness, full-category
supplement and per-system baseline reports
([#1498 comment 7173082854](https://github.com/hcoona/three/issues/1498#issuecomment-7173082854),
[#1498 comment 7185613521](https://github.com/hcoona/three/issues/1498#issuecomment-7185613521),
[#1491 comment 7173083668](https://github.com/hcoona/three/issues/1491#issuecomment-7173083668),
[#1491 comment 7185614792](https://github.com/hcoona/three/issues/1491#issuecomment-7185614792),
[#686 comment 7173099158](https://github.com/hcoona/three/issues/686#issuecomment-7173099158),
[#686 comment 7185615455](https://github.com/hcoona/three/issues/686#issuecomment-7185615455);
independent `research-evidence-review` receipts in
[#1498 comment 7173281357](https://github.com/hcoona/three/issues/1498#issuecomment-7173281357)
and
[#1498 comment 7185614009](https://github.com/hcoona/three/issues/1498#issuecomment-7185614009)):
expanded `permissive` W4a intake admitted `3,160` two-staff piano scores (`60`
`OpenScore Lieder` + `3,100` `PDMX`, `3,051` works with `306` `synth_val` works,
`0` `TEST` overlap), `w6-slice-a-package-formal-4` (`e7250dca`) and the
`MuseScore Studio 4.7.7.261109195` rarity-interleaved supplement
`w6-slice-a-package-formal-6` (`bf1aedf4`, `1,808` rendered pages, `187` passed /
`168` dropped variants, `3,007` new `MuseScore` crops) packaged self-contained
`w6-slice-a-package-formal-6/datasets/` (`w6-crops-20k`: `18,000` `synth_train`

- `2,005` `synth_val` crops, `5,845` page-box rows; `w6-crops-50k`: `45,004`
  `synth_train` + `5,001` `synth_val` crops, `14,569` page-box rows; plus shared
  `datasets/assets/` PNGs) with non-zero supervised positive crops across all
  `27 / 27` W1 `CONTENT_CATEGORIES` in both splits of both milestones (`0` shared
  canonical composers between `synth_train` and `synth_val`), non-formal
  synthetic-fixture CPU smoke (`w6-slice-a-smoke-2`) verified
  the locked `54`-wheel `w6-train-venv` and tiny-config steps across `3` Arm A
  processors (`Qwen3-VL-2B`, `Qwen3.5-2B`, `PaddleOCR-VL-1.6`), Arm B, 2-class
  `D-FINE` / `RT-DETRv2` page detectors, constrained decoding, synthetic 4-fold
  calibration and W7 sidecars, and offline per-system `copista-28m@44464d1` on
  `TRAIN_DEV` (`w6-slice-a-copista-formal-2` at `01c5acce`, `0` `TEST` touches)
  parsed `16 / 16` assembled pieces (`253 / 318 = 79.56%` `comb_dp_blind` crops)
  with converged-aspect-masked Layer-1 `A`-error `0.645749` (`638 / 988`, with
  missed/unparsed oracle-system measures forcibly unmasked and charged
  fail-closed; unequal in denominator and not a paired comparison with Stage S0
  draft's converged-aspect-masked `0.201814` = `178 / 882`) and `52.81%` (`94 /
178`) Layer-1 / `55.48%` (`81 / 146`) in-vocab Layer-2 blind second-reader
  recall on converged-aspect-masked draft errors at `320 / 1,602` (`19.98%`)
  flagged draft measures (`443,814,298 / 15,000,000,000` Slice A download bytes,
  `18,150 / 35,000` settled charged pages from `18,149` actual rendered pages plus
  `1` failed-start minimum charge, `3 / 10` Copista invocations, `56,639,196,692 /
100,000,000,000` Slice A disk bytes). Under the retired W6 GPU Slice B grant
  ([PR #1906](https://github.com/hcoona/three/pull/1906)) and the Slice B
  protocol/lock extension
  ([PR #1942](https://github.com/hcoona/three/pull/1942), defect-fixed in
  `#1946`, `#2009`, `#2012`, `#2027` and `#2028`), W6 GPU Slice B
  ([Issue #1498](https://github.com/hcoona/three/issues/1498), accepted and
  closed; [Issue #1491](https://github.com/hcoona/three/issues/1491) /
  `#1494`–`#1496`) completed its authorized local WSL2 `NVIDIA GeForce RTX 4090`
  (`24 GiB` VRAM) execution runs through `w6-slice-b-pilot-final-1` at
  `661eabea`
  ([#1498 comment 7250903040](https://github.com/hcoona/three/issues/1498#issuecomment-7250903040),
  [#1491 comment 7250903588](https://github.com/hcoona/three/issues/1491#issuecomment-7250903588),
  [#686 comment 7250903863](https://github.com/hcoona/three/issues/686#issuecomment-7250903863);
  independent `research-evidence-review` receipt in
  [#1498 comment 7250903346](https://github.com/hcoona/three/issues/1498#issuecomment-7250903346);
  owner acceptance and variance/no-retrain disposition in
  [#1498 comment 7252156153](https://github.com/hcoona/three/issues/1498#issuecomment-7252156153)):
  zero-shot `E0` (`Qwen3-VL-2B`, `Qwen3.5-2B`, `PaddleOCR-VL-1.6`) and evaluated
  `20k` checkpoints recorded `1.000000` Layer-1 `A`-error on `TRAIN_DEV` (`0`
  zero-error measures, while vision+language LoRA reduced `Qwen3-VL-2B`
  `w6-crops-20k` `synth_val` loss by `-40.42%` over language-only LoRA),
  `RT-DETRv2-r18vd` reached unthresholded `0.978337` `system AP75` / `0.985806`
  `measure AP75` on `synth_val` (`0.927856` unthresholded `system AP75` and
  `262 / 323 = 81.11%` exact `2`-staff `1:1` box matches at fixed `synth_val`
  `tau_system = 0.425` on `TRAIN_DEV`, trailing classical `comb_dp_blind` at
  `318 / 323 = 98.45%`), Arm B `MonkeyOCRv2-S` (`w6-crops-50k`, `4,500` steps,
  `lr = 1.5e-4`) assembled `53 / 318` valid `TRAIN_DEV` systems across `12 / 16`
  pieces (`1.000000` Layer-1 `A`-error), the post-`#2009` `w6-crops-50k` Arm A
  winner `Qwen/Qwen3.5-2B` (`r = 32` vision+language LoRA, `520` steps,
  `lr = 1e-4`, `synth_val` loss `0.060497`) achieved `39` zero-error Layer-1
  measures on `TRAIN_DEV` (`pooled_layer1_all = 0.975640`,
  `pooled_layer1_converged = 0.992298`, cross-validated model-selection evidence
  conditional on selection across `TRAIN_DEV`), `80`-step `4`-fold
  `synthetic_continuation` outperformed `1:1` scheduled `real_plus_synth_replay`
  (`55` vs. `12` zero-error Layer-1 measures, conditional on upstream synthetic
  finalist selection, freezing `selected_regime = "synthetic_only"`), and the
  single pre-registered `"W6-pilot-final"` frozen-`TEST` pass
  (`w6-slice-b-pilot-final-1`, `107 / 111 = 96.40%` `comb_dp_blind` `1:1` box
  matches) produced `21` zero-error Layer-1 (`20` exact Layer-0) measures on
  untouched `TEST` (`0.951389` Layer-1 point estimate vs. Stage S0
  `copista-28m@44464d1` `0.979167`, paired ratio `0.971631`, `95%` CI
  `0.902703..1.000000` reaching `1.0`; vs. Stage S0 `agent-build-01` `0.458333`,
  ratio `2.075758`; `412 / 432` = `0.953704` Layer-0 vs. `copista-28m`
  `424 / 432` = `0.981481`; `0 / 8` `G2` gates passed; identical `10%`
  `0.136364` and `20%` `0.196970` Layer-1 blind second-reader recall vs.
  `copista-28m` alongside `102 / 107` mandatory-abstention crops where `7`
  direct single-system failures preceded `95` `upstream_carry_gap` abstentions;
  aggregate calibration on unmasked in-vocab Layer-2 errors including
  unmatched/forbidden measures scored as `0.0`-confidence errors:
  `AUROC = 0.999768`, raw `ECE = 0.001864` / Platt `ECE = 0.003412`), spending
  `22,944,716,843 / 60,000,000,000` Slice B download bytes,
  `28 / 40` `train_gpu` starts, `28 / 30` `eval_traindev` starts, `1 / 1`
  `pilot_final_test` pass (`1 / 3` cumulative pilot `TEST` touches; `2 / 3`
  retained), `0 / 5,000` `render_diag` pages, and `2,779,718,291 /
150,000,000,000` Slice B disk bytes. Under the retired W7 `TRAIN_DEV` grant
  ([PR #2047](https://github.com/hcoona/three/pull/2047), amended in
  [PR #2056](https://github.com/hcoona/three/pull/2056); implemented in
  `#2055`, `#2058`, `#2067` and `#2130`), W7
  ([Issue #1499](https://github.com/hcoona/three/issues/1499)) and
  [Issue #1986](https://github.com/hcoona/three/issues/1986) (verified and
  closed) landed `OMR-REQ-032` (`FirstReading` / `rebind_score_edition`
  whole-edition rebinding, single-authority `w2-touch-log.jsonl` `Pilot.Issue` /
  `Pilot.Recover` lease recovery, `#2004` `REAL_TRAIN` `training_voices=True`
  parity, and `<= 3`-beam carry-decoupled blind segment resumption) and
  completed offline `TRAIN_DEV` development/ablation evaluation
  `w7-traindev-formal-4` at `d706babc` (`0` `TEST` touches; `4 / 15` starts and
  `4,292,793 / 20,000,000,000` disk bytes settled; results in
  [#1499 comment 7279545287](https://github.com/hcoona/three/issues/1499#issuecomment-7279545287)
  with receipt [`7279546044`](https://github.com/hcoona/three/issues/1499#issuecomment-7279546044),
  [#1986 comment 7279546825](https://github.com/hcoona/three/issues/1986#issuecomment-7279546825)
  with receipt [`7279547706`](https://github.com/hcoona/three/issues/1986#issuecomment-7279547706),
  and [#686 comment 7279549984](https://github.com/hcoona/three/issues/686#issuecomment-7279549984)):
  carry-decoupled decoding eliminated `upstream_carry_gap` (`286 -> 0` on
  `Qwen/Qwen3.5-2B`, `249 -> 0` on `MonkeyOCRv2-S`), lifting `Qwen/Qwen3.5-2B`
  valid blind systems `3.00x` (`16 -> 48 / 318`) and zero-error Layer-1 measures
  to `98 / 882` converged (reducing converged Layer-1 error rate from `0.962585`
  legacy prefix to `0.888889`) and `163 / 1,601` all (all-measure Layer-1 error
  rate `0.898189`), while `<print>` system-windowed two-reader
  routing (`multi_routed_arma_then_armb`, `841 / 1,602` union-aligned draft
  measures, `FreezeFlags` sealed pre-`Reveal`) reached `0.202247` (`36 / 178`)
  converged L1 recall at `10%` (`160` measures, surpassing `copista-28m`'s
  `0.185393`) and `0.320225` L1 / `0.321918` L2 at `20%` (`320` measures,
  below W7's `>= 0.50` `@ <= 20%` GO threshold). Under the retired W8 GPU grant
  ([PR #2139](https://github.com/hcoona/three/pull/2139), implemented and
  extended in `#2141`, `#2151`, `#2152`, `#2243`, `#2247`, `#2249`, `#2259` and
  `#2275`), W8 ([Issue #1500](https://github.com/hcoona/three/issues/1500)) and
  W7 ([Issue #1499](https://github.com/hcoona/three/issues/1499)) provisioned the
  isolated CUDA-accelerated `w8-gpu-venv` (`fla-core` + `causal-conv1d`
  dispatches verified on local WSL2 `NVIDIA GeForce RTX 4090` `24 GiB`),
  audited `(768, 3,072)` two-stage token caps (`100.00%` domain / `99.96%`
  `Qwen3.5-2B` BPE on `5,001` `synth_val` crops), executed the `4`-fold
  `TRAIN_DEV` real-data learning curve (`0%` control / `25%` / `50%` / `100%` /
  `100%+silver`), verifiable-reward GRPO (`40` steps; `102 / 882` zero-error
  L1, failing parent `L3` `G2` by `-6.85 pp`), and measure-level `?(R)` salvage
  with unique implicit-tuplet recovery, unprinted root-meter consensus,
  monotonic `Layer 1` primary routing, and RAM/VRAM-bounded multi-worker shard
  inference, qualifying on `w8-eval-100pct-silver-salvage-formal-5` at
  `6ed9ce1d` (`16 / 16` parsed pieces, `263 / 318` valid systems [`107` clean +
  `156` salvaged with `286` `?(R)` measures], `326 / 882` converged zero-error
  L1 measures [`0.6304` converged L1 error rate; held-out Book 2 `G6` Fold `1`
  `0.4728` converged L1 error rate], `8 / 8` `G2` categories passing vs. both
  W7 `formal-4` and `1:1` matched unsalvaged parent
  `w8-eval-100pct-silver-formal-2`, and routed SR `@ 20% = 0.3652` L1 /
  `0.3493` L2); after qualification, pre-registration bound the already-settled
  full-`TRAIN_DEV` production refit (`w8-fw-100pct-silver-prod-formal-1`) and
  the runner executed the single pre-registered `"W8-pilot-final"` frozen-`TEST`
  evaluation (`w8-pilot-final-1` at `6ed9ce1d`, `pilot_touch_index == 2 / 5`,
  `3` cumulative pilot touches retained; results in
  [#1500 comment 7421824699](https://github.com/hcoona/three/issues/1500#issuecomment-7421824699)
  with independent `research-evidence-review` & `scan-public-report` receipt
  [`7421832483`](https://github.com/hcoona/three/issues/1500#issuecomment-7421832483),
  [#1499 comment 7421825620](https://github.com/hcoona/three/issues/1499#issuecomment-7421825620),
  and
  [#686 comment 7421826501](https://github.com/hcoona/three/issues/686#issuecomment-7421826501)):
  on frozen `TEST` (`7` pieces / `432` measures, `107` blind crops), `Arm A`
  reached `80 / 107` (`74.77%`) valid systems (`0` `upstream_carry_gap`,
  `16.0x` vs. `W6-pilot-final`'s `5 / 107`) and `108 / 432` (`25.00%`)
  zero-error Layer-1 measures (`0.7500` pooled Layer-1 error rate vs.
  `W6-pilot-final` `0.9514` and Stage S0 `copista-28m` `0.9792`, while still
  trailing Stage S0 `agent-build-01` `0.4583`), and blind second-reader recall
  at `20%` (`86` measures, `FreezeFlags` sealed pre-Reveal; `late_survivor_*`
  archive join not recorded in `w8-pilot-final-public.json`) reached `0.2374`
  L1 / `0.2431` L2 (`Arm A` alone) and `0.2222` L1 / `0.2155` L2
  (`multi_routed_arma_then_armb`, vs. Stage S0 `copista-28m` `0.1970` L1 /
  `0.1878` L2, both below W7's `>= 0.50` GO bar), spending `1,798,658 /
5,000,000,000` W8 download bytes, `2 / 5` `setup_venv`, `19 / 40`
  `train_gpu_w8`, `17 / 35` `eval_traindev_w8`, `1 / 1` `pilot_test`, and
  `1,227,768,044 / 60,000,000,000` W8 disk bytes. With all W1–W8 execution
  [Delivery Wave](../../../../docs/delivery-wave.md) entries retired on
  completion, current work authorization and routine-maintenance boundaries
  follow the [Delivery Wave](../../../../docs/delivery-wave.md) and
  [record policy](../../../../docs/governance/record-system.md#work-authorization-and-concurrency)
  ([Issue #686](https://github.com/hcoona/three/issues/686) is the overall
  planning work carrier; see [Agent handoff](docs/agent-handoff.md)). Local
  W6–W8 checkpoints remain outside the repository; there is no accepted
  production recognizer, model packaging or release.

## Usage

From the repository root:

```shell
uv run --package sheet-music-omr sheet-music-omr validate FILE...
uv run --package sheet-music-omr sheet-music-omr canonicalize FILE
uv run --package sheet-music-omr sheet-music-omr assemble FILE... [-o OUTPUT]
uv run --package sheet-music-omr sheet-music-omr to-musicxml FILE [-o OUT]
uv run --package sheet-music-omr sheet-music-omr from-musicxml FILE [-o OUT]
uv run --package sheet-music-omr --group dev pytest src/private/app/sheet-music-omr/tests
```

`validate` prints one `path:line:column: class/rule: message` line for each
error and one `review:` line for each review marker, and exits with 1 when a
file is invalid. `canonicalize` writes the canonical text of one valid file.
`assemble` writes the assembled score to standard output or `OUTPUT`, and
reports errors and review items on standard error. It exits with 0 on
success, 1 on failure and 3 when review markers or extended trills need a
person.
`to-musicxml` writes the MusicXML 4.0 of one valid assembled score to standard
output or to `OUT`. It exits with 1 and writes no MusicXML when the score is
invalid, holds review markers or holds content that the converter cannot
convert faithfully.
`from-musicxml` reads a `.musicxml` or compressed `.mxl` file and writes the
canonical text of the assembled score to standard output or to `OUT`. It exits
with 1 and writes no score when the file is unreadable, is not one part on two
staves or holds content that the converter cannot convert faithfully.

The W1 round-trip measurement harness runs the
[comparison protocol](docs/comparison-protocol.md) on Windows or from WSL2
using the Windows host's MuseScore Studio 4 installation. Its run and download
directories must be outside every local repository worktree:

```powershell
uv run --package sheet-music-omr --group dev `
  python -m sheet_music_omr.harness COMMAND --run-dir RUN --downloads DOWNLOADS [options]
```

`preflight` and `pilot` invoke `pytest` in the active interpreter, so include
`--group dev` when running the harness.
The commands, in order, are `preflight` (with `--prior-total` and `--basis`
when initializing a fresh shared `DOWNLOADS/download-ledger.json`), `download`,
`select`, `run` (with `--gold-status`, `--gold-cache` and `--jobs`), `report`,
`replay-req012` (with `--manifest` for the frozen `OMR-REQ-012` replay) and
`tokenizer-counts` (for the W1 tokenizer-counts protocol). `preflight`,
`select`, `run` and `pilot` accept optional
`--musescore` and `--settings` path overrides. `view --id ID [--measure N]`
shows one file's differences by measure, and `pilot [--fixtures FILE...]` runs
every phase on repository fixtures. A stop condition is recorded in
`RUN/run.json` and exits with 2.

The W4/W5 [synthetic and detector CLI](docs/synthetic-protocol.md) exposes its
arguments through:

```shell
uv run --package sheet-music-omr python -m sheet_music_omr.synthetic --help
```

Use `setup-w4-w5` to provision the metered external tools, `intake-w4a` to
build the audited permissive source partition, `run-s3` for the dual-renderer
proof, `run-w5-detectors` (`--mode traindev` or `--mode locked92 --formal`) for
the system-detector benchmark and assembly checks, and
`validate-assembly --expected-systems K FILE...` to validate ordered system
documents without starting a proof run. Directory confinement, formal execution
bounds, isolation rules, and single-pass gates are specified in the
[synthetic data and system-detection protocol](docs/synthetic-protocol.md#environment-tool-isolation-and-mutable-source-rechecks);
external provisioning, batch rendering and private-page runs require an
accepted [Delivery Wave](../../../../docs/delivery-wave.md) entry. W6 Slice A
bulk crop packaging, clean training-stack smoke verification and offline
per-system `copista-28m` baseline rules are specified in the
[training, bulk-packaging and page-detector protocol](docs/training-protocol.md)
and exposed through:

```shell
uv run --package sheet-music-omr python -m sheet_music_omr.training --help
```

Use `setup-w6-slice-a`, `smoke-w6-stack`, `package-w6-crops`,
`package-w6-musescore-supplement`, `run-copista-per-system`,
`setup-w6-slice-b`, `train-w6-gpu`, `eval-w6-traindev`, `run-w6-replay`,
`run-w6-pilot-final`, and `scan-public-report` as specified in the
[training, bulk-packaging and page-detector protocol](docs/training-protocol.md).

Each worker call has one 300-second bound, which includes starting a fresh
worker. Some calls hold more than one of the protocol's steps: the content
pass with the supplementary checks, the text-space check's two reverse
conversions, and each gold piece's whole system-assembly test (the baseline's
content and layout passes run in separate 300-second worker calls). A timeout
of one of these calls is counted as a failure under the protocol's failure
rule, but the bound is stricter than the protocol's per-step bound, so the
results carrier lists any such timeout for the owner to review before its
figures are used.

The W2/W3 evaluation and real-data alignment CLI runs the
[evaluation and real-data alignment protocol](docs/evaluation-protocol.md)
with external `--run-dir` and `--downloads` directories:

```powershell
uv run --package sheet-music-omr `
  python -m sheet_music_omr.evaluation COMMAND --run-dir RUN --downloads DOWNLOADS [options]
```

The sequence is `setup-copista`, `align`, visual inspection of all 92
`RUN/overlays/<gold_id>-p<NN>.png` images (updating
`RUN/alignment/box-overrides.json` and re-running `align` if any box clips
notation), `approve-overlays --overlays-sha256 SHA256 --note NOTE`,
`run-copista` and `score-s0` (with `--formal` on `align`, `run-copista` and
`score-s0` for clean-tree formal runs).

### Can the returned crops distinguish the answers?

Suppose a page has two systems. An edit adds a lower voice only on the
second system. If both versions return just the same first crop, a reader
of those pixels alone must give the same answer to both. Also watch for
the reverse shortcut: if the second system returns only when two notes
are tied, always answering “tied” is perfect on the returned examples.
It says nothing about recognizing a repeated attack.

After freezing a small, labeled exercise, use the
[crop evidence check](src/sheet_music_omr/evaluation/crop_evidence.py)
to count exact input conflicts. Here the bytes are invented:

```python
from sheet_music_omr.evaluation.crop_evidence import GrayCrop, crop_answer_limits

first = GrayCrop(2, 1, b"\x00\xff")
answers = {"a": "one voice", "b": "two voices", "c": "two voices"}
returns = [("a", (first,)), ("b", (first,)), ("c", ())]
limits = crop_answer_limits(answers, returns)
assert limits.cases == 3 and limits.cases_in_conflict == 2
assert limits.maximum_exact == 2
assert limits.maximum_abstaining_on_empty == 1
```

Supply every planned case, using `()` for no returned crops. A missing
record is an error. Match the complete ordered sequence of widths, heights
and decoded grayscale bytes, not filenames or compressed encodings. For
each distinct input, a deterministic reader can match at most the most
frequent **whole answer**. Sum those counts, skipping the empty input's
contribution if it must abstain. Keep the full denominator either way.

This is an in-memory diagnostic, not a score or a prediction rule.
The caller verifies the roster, correspondence and answer equivalence.
Other inputs such as a page, draft, prompt or carried state can change
the bound. Different pixels can still hide a mark, and differences in
dimensions alone can reveal a choice. Check [the actual image and its
reference](docs/recognition-design.md#choose-the-reference-for-the-image)
separately. See the [self-authored controls](tests/test_crop_evidence.py).

### Check a saved reading before scoring it

The [W8-compatible candidate path](src/sheet_music_omr/training/w9_scoring.py)
takes a **selected system reading**, not the model's first beam. W8 could
restore a missing tuplet or infer a meter without marking the system as
salvaged. A later system can inherit earlier repairs. Dropping explicit
salvage rows cannot reconstruct what the model first saw or proposed.

For a [baseline comparison](docs/training-protocol.md#w9-recognition-and-model-evaluation-protocol):

1. Independently authenticate the original export and settings, draft,
   ordered crop digests and input calibrators. A rejected beam can leave
   a score on an abstention. The [saved-system reader](src/sheet_music_omr/training/saved_systems.py)
   checks row consistency but cannot recover missing crop identities from
   an abstention. It preserves the original text even when the canonical
   spelling differs.
2. Give `freeze_w8_compatible` only verified blind inputs. Keep its
   `commitment()` separately. Compare both budgets for each reader, the
   primary-first route and the union against an independent W8 pass and
   the historical flag file. A matching count is not a matching list.
3. Only after both commitments match, use `score_frozen_candidate` with
   the retained commitment and verified references. Report each reader's
   own transcription separately. The two combined policies rank locations
   in the initial draft; neither produces a combined transcription. Use
   [post-reveal accounting](src/sheet_music_omr/evaluation/review_opportunity.py)
   to count distinct errors reached by those locations.

A page with no detections remains in the candidate's page inventory and
its reference bars count as unmatched. The original W8 pass could instead
stop on a reference page absent from its detection map. Such a stop is not
a successful replay. Do not silently narrow either input.

These functions work in memory. They do not authenticate a run, acquire
data, launch a model or authorize revealing a reference. For self-authored
software examples see [saved rows](tests/test_saved_systems.py) and
[blind rankings and scores](tests/test_w9_scoring.py).

### Rehearse a Spot reservation offline

[SpotLedger](src/sheet_music_omr/training/spot_reservations.py) exercises
[the reservation model](docs/models/SpotReservations.tla) on a private
local Linux filesystem. It has no cloud client. Run the [synthetic cases](tests/test_spot_reservations.py)
with the development environment:

```shell
uv run --package sheet-music-omr --group dev pytest src/private/app/sheet-music-omr/tests/test_spot_reservations.py
```

A GPU job and a storage operation have different bounds. Both permanently
consume their full reservation before the fake effect. If the callback
loses its reply, inspect from the last trusted head. Even a second request
that would fit exactly must wait for terminal, billing and cleanup evidence.
Recording smaller charges does not restore the difference. A corrected
settlement or excess charge blocks further admission.

Use fresh histories only for independent fixtures. Never initialize over
lost history. Keep the directory outside checkouts and do not reenter the
controller from the callback: it runs under the exclusive file lock. A
local lock cannot exclude another host, and the chain cannot detect a
rollback to a stale trusted head. The caller must establish continuity,
sole control, stable storage, and the identity, bounds and receipts behind
the digests. Passing a rehearsal cannot satisfy the other
[backend checks](docs/training-protocol.md#w9c-development-backends).

### Check fresh work groups before rendering

For [fresh W9c intake](docs/synthetic-protocol.md#identify-works-before-generating-variants),
check the **work** separately from the **partition**. Two editions of one
composition count once. Another work by the same composer counts separately,
but it cannot go into a different partition. A credit change on a duplicate
can connect two otherwise separate composer groups.

An unnumbered title might match both No. 8 and No. 9. Attaching it to the
first match makes the answer depend on input order. Sorting the rows would
make that guess repeatable, not correct. Supply both uncertain links and
the conflicting numbers to the [work checker](src/sheet_music_omr/training/work_partitions.py).
It holds the entire unresolved group. Do not use it to regroup historical W6.

```python
from sheet_music_omr.training.work_partitions import work_constraints

plan = work_constraints(screened_sources, work_links, previous=prior_snapshot)
snapshot = plan.freeze(proposed_roles)
candidate_works = sum(len(group.active) for group in plan.components)
```

Use `previous=None` only for the first intake. Supply the complete rescreened
roster and links, including earlier sources and decisions. Use private,
stable IDs and the canonical score digest before generating variants.
`active` lists candidate work groups, not qualified images. Assign each
active source to `fit`, `monitor` or `evaluation` by the separately frozen
recipe. Do not assign held sources. If a component touches one prior role,
its active works inherit that role. If it joins two or more distinct prior
roles, hold the entire component. Keep earlier snapshots:
`snapshot.assignments` includes historical roles even for a source now in
`snapshot.held`.

The caller authenticates the roster, prior use, screening decisions, links,
seed and assignment rule. A missing link cannot be inferred from two IDs.
This check does not replace rights, exclusion, transposition and similarity
checks, final manifest review or the minimum support decision. See the
[self-authored examples](tests/test_work_partitions.py).

#### Look for a missed transposition

Different credits and different score digests can hide a transposition.
The optional [shift screen](src/sheet_music_omr/training/shift_witnesses.py)
compares complete synthetic scores before annotation. Supply one
`(source_id, AssembledScore)` per screened source. Bind its `score_sha256`
to the UTF-8 bytes of `write_document(score)`. The screen parses that text
and checks the resulting score. Compare all the scores in one invocation;
screening each proposed partition separately misses the very links that
matter.

```python
from sheet_music_omr.training.shift_witnesses import shift_witnesses

warnings = shift_witnesses(screened_sources, scores)
links = set(work_links) | warnings.unresolved_links()
plan = work_constraints(screened_sources, links, previous=prior_snapshot)
```

Use a reusable source roster and retain previous links on extension. The
example leaves every new warning unresolved, so the work checker holds the
connected groups. Inspect both lists of warnings before deciding identity:

- `heads` compares the onset and duration of every pitched head. Two tied
  quarters match two genuine attacks here.
- `attacks` follows each named tie to its last member. Those tied quarters
  now match a half note instead. Repeating a pitch does not extend a tie.

Both comparisons retain simultaneous duplicates, exact time and total
length. They allow one chromatic shift across both staves, using resolved
accidentals and octave lines. Neither expands repeats. Both can match a
shared-stem chord to separate voices, so **neither checks the printed
answer**. One changed pitch can defeat both. Identical canonical copies
already group by digest. Review markers, grace notes, later-ending tie-ins
and scores without a pitched attack stop the screen. See the
[boundary cases](tests/test_shift_witnesses.py). A warning is not a work
identity, and no warning is not proof of independence.

### Prepare paired synthetic systems

For an authorized [W9c fitting run](docs/synthetic-protocol.md#w9c-paired-score-and-image-qualification),
use the [paired factory](src/sheet_music_omr/training/paired.py) inside the
isolated preparation worker. Start with an eligible structured score, not a
scan to transcribe. Freeze the result of `inject_annotations` (including
its MusicXML, canonical text and injection log) before rendering it.

```python
pairs = prepare_verovio_pairs(
    variant, style, downloads_dir, scratch_root, ledger,
    text_fonts=dejavu_serif_dir, run_seed=run_seed,
    layout_round=layout_round, view=1,
    max_pages=max_pages, max_scratch_bytes=max_scratch_bytes,
)
```

Each returned system has **one** `target_text_v2`, prompt and category mask
for `clean.png` and `scan.png` (in-memory bytes). The factory splits the
edited source at the actual printed breaks, checks full reassembly and
withholds the whole rendering on failure. A change from finger 1 to 4 must
not disappear in rasterization. The worker checks pinned font bytes and
text probes, then tags heads and fingerings on copies of the same drawing.

The controlled path also supports one plain numeric metronome per page
with an undotted half, quarter or eighth note. It draws the beat from the
installed Verovio outline, preserving its baseline and advance. It checks
the beat, equals strokes and tempo digits separately from fingerings. Other
inline music runs remain unsupported. Missing or changed pinned assets stop
the job; do not substitute a host font or delete the mark.

The factory checks local ink on both pages and crops. Call
`pair.check_processor_images(clean_rgb, scan_rgb)` on the actual full-frame
input reconstructions, not thumbnails.

For an additional [fingering screen](src/sheet_music_omr/synthetic/fingering_ink.py),
pass `verify_fingerings=True` to `prepare_verovio_pairs`. The same screen
then runs on clean and scanned pages, normalized crops and the two
reconstructions supplied to `check_processor_images`. If any check fails,
withhold the **whole edition**, not just the affected view.

For example, a gray stroke can extend beyond the solid black foot of a
printed `1`. The screen projects all pixels changed by suppressing that
digit. It reads the original rectangle, not a mask in the shape of the
expected number. It compares all five shapes drawn separately from the
pinned bold font, then checks the answer and [head order](docs/text-format.md#marks-and-words).
A digit above a vertical triad cannot label just its lowest note. This
conservative check can also reject legible marks, including staggered or
side-by-side placements. It does not search for untagged digits.

To diagnose a wrong or unreadable digit without rendering the page again,
pass `on_digit_rejected=failures.append` with a local list to the preparation
call and separately to `check_processor_images`. With the fingering screen
enabled, the callback receives the scan key, page-local system, clean or
scanned view, stage and failed digit before the usual rejection. The digit
includes the note ID, expected and observed values (`None` for an abstention),
frame size, grayscale frame digest, box and the **unmasked grayscale bytes**
read by the probe. Keep this record private with the run. The factory does not
save it or carry the callback to a later call. A callback error propagates.
Clipping, contrast and attachment failures are not digit-shape decisions.

Set `verify_notes=True` for a separate [written note check](src/sheet_music_omr/synthetic/note_checks.py).
You can use both options together. For example, an F sharp in the key
signature does not require a sharp on the next F. A printed natural on
that F does need its own sign. The check compares the written staff
position, chord membership, opening clef and key, and explicit accidentals.
It checks duration cues including open heads, stems, flags, dot columns,
rests and which consecutive stems each beam joins. For every note or
chord with a printed stem, the source must [state its direction](docs/text-format.md#marks-and-words)
with `up` or `down`. If the engraver supplies a stem direction that the
source leaves unspecified, this option withholds the whole edition.

The worker colors and suppresses those additional marks on copies of
the same drawing. The check requires local contrast through the same
views, including the processor images you supply. A failed check holds
the entire edition. This conservative subset requires fixed ordinary
clefs and does not handle in-system key changes. It does not establish
sounding pitch, complete voice and tuplet interpretation, ties or text.

These are candidates, not an ingestion manifest. Ink contrast does not prove
unique attachment or legibility of every symbol. Keep rights, work groups,
input hashes, failures and remaining visibility checks with the batch. The
[matched comparison](docs/training-protocol.md#w9c-matched-data-comparisons)
separately requires effective supervision, exposure and evaluation checks.

#### Check a single-image training prompt

For the pinned Qwen3.5-2B non-thinking template, decode just the prompt
tokens with special tokens intact and whitespace cleanup disabled. Pass
that string to [`matches_qwen35_prompt`](src/sheet_music_omr/training/prompt_envelope.py)
with the expected system state and the image token count from the checked
grid after spatial merging. Do not infer either from the string under test.

On the initial system, the last field ends at `Incoming header:` with
no space before the end marker. The earlier empty `Carry in:` field still
has a space before its newline. Checking only the fields could miss an
extra instruction before the image or after the user turn. This optional
check covers the complete prompt, not the [training path](docs/training-protocol.md#choose-the-training-path)
checks on pixels, token IDs or supervision. See the [string examples](tests/test_prompt_envelope.py).

#### Isolate a mark before rendering

For a controlled example, use
[`inject_mark_contrasts`](src/sheet_music_omr/synthetic/injector.py) on
the **same complete score**. Switching categories in the bulk sampler can
change later random draws, even with the same seed. For example, adding
fingerings can move an expression and change its spelling.

```python
cells = inject_mark_contrasts(score, seed=seed, first_measure=3)
```

Here the first row adds no expression. The next two add the same word
at the upper opening of measure 3 or 4. In each row, the three columns
leave one bass note in measure 5 unmarked or add one of two different
digits there. Each `cell.variant` has its own full target, MusicXML and
injection log. Native marks stay in place. An unavailable site or no
sampled shortfall in either category gives an empty tuple.

Choose the window before rendering. Check whether all three measures
actually share the same system, context and other notation across the
nine drawings. Verify the printed word and its
[onset](docs/text-format.md#directions) separately: the paired factory
does not check expression ink. Keep the failures. These are related
controls, not nine works, an ordinary density sample or a training grant.

#### Vary the metronome beat

To [test whether the reader follows the printed beat](docs/recognition-design.md#compare-single-edits-on-the-same-music),
choose the measure and number before rendering:

```python
cells = inject_metronome_contrasts(score, seed=seed, measure=1, per_minute=96)
```

The [injector](src/sheet_music_omr/synthetic/injector.py) returns four
whole editions in order: no new mark, then an undotted half, quarter
and eighth beat at the same printed number. Each `cell.mark` describes
the addition or is `None`; `cell.variant` includes the full answer,
MusicXML and injection counts. Existing marks stay in place.

Invalid one-based measure numbers or nonpositive or noninteger rates
raise `ValueError`. For valid inputs, the isolated N4 density draw must
leave room for a new tempo. The measure must have no tempo and open
with a note or chord outside a tuplet in the only upper voice (voice 1).
An incoming tie on that attack, or a direction, grace note or staff
crossing at that onset, rules it out. An unavailable site or no N4 gap
gives an empty tuple. The helper does not search later measures or change
the ordinary sampler. Check actual placement and the one-metronome page
limit above before comparing versions.

#### Vary a second voice

Use [lower_voice_contrasts](src/sheet_music_omr/synthetic/voice_contrasts.py)
to compare [entries and exits](docs/recognition-design.md#test-where-a-second-voice-enters-and-leaves)
before annotation. For example, on an eligible piano score with four
up-stem half notes on staff 2, all C3 or higher:

```python
from sheet_music_omr.model import Pitch
from sheet_music_omr.synthetic.voice_contrasts import lower_voice_contrasts

cells = lower_voice_contrasts(
    score,
    first_measure=1,
    staff=2,
    pitches=(Pitch("G", None, 2),) * 4,
    control="chord",
)
```

Each of the 16 whole editions has four independent choices in bar order
(`second_voice`, all false first). True adds an untied down-stem half note
on voice 2. For a C3 above G2, the false cases are:

| `control`    | One line on staff 2   | What it controls for                         |
| ------------ | --------------------- | -------------------------------------------- |
| `absent`     | `C3/2[up]`            | No extra head, not a second line with a rest |
| `chord`      | `G2+C3/2[up]`         | Same pitches, onsets and lengths             |
| `successive` | `C3/4[up] G2/4[down]` | Same stem directions, different timing       |

Use full 2/4 bars with both staves and no cross-staff events. On the
selected staff use voice 1 alone, only up-stem notes without graces.
Keep the unmarked lower pitch at least a diatonic third below every
head there. `absent` also allows moving lines and chords. The other two
controls require one plain half note per bar. An invalid request raises
rather than searching for a different window or returning part of a set.

Keep the source and structural edit parameters with each `cell.score`.
For an unchanged annotation pass use `inject_annotations` with
`enabled_categories=()`; its annotation log does not describe the voice
edit. Check the actual printing, boundaries and supervision separately.
These are symbolic controls, not another split or a bulk sampling default.

#### Check who plays a note

After freezing the autonomous first reading, use
[observe_voice_ownership](src/sheet_music_omr/evaluation/voice_ownership.py)
on a synthetic exercise with independently matched systems and bars:

```python
from sheet_music_omr.evaluation.voice_ownership import observe_voice_ownership

observation = observe_voice_ownership(
    reference_systems, first_reading, autonomous=confirmed_first_pass
)
```

The caller verifies the reference, correspondence and provenance. Keep
`unavailable` cases in the roster, not as zero errors. For a complete pair,
inspect `members` on **both** staves. Each row keeps all owners at a written
pitch, measure, onset, duration and source and displayed staff. An empty
side means missing or extra. `attack_owner_changed` compares staff-local
voice numbers only for unique new attacks with the same chord membership.
`None` means no such comparison, including a tied continuation on either
side. Check `continuation` and the named tie's `tie_from` separately. Its
event and chord-member indices locate the source within that assembled
score, not across revisions. A later ending's `{tie-in}` has no named start.

An owner difference does not identify the cause. Matching rows do not
establish a correct score: even an entire printed rest can be missing.
Keep the [whole reading and its surroundings](docs/recognition-design.md#test-where-a-second-voice-enters-and-leaves)
as the primary check. The observer does not align, repair or rescore
predictions. See the [symbolic examples](tests/test_voice_ownership.py).

#### Hold either member of a chord

Select the bar **before** a bass dyad. Both bars need a single bass
voice, with the preceding note matching one member. The whole piece must
use G2 and F4 clefs, no key alterations, full 3/4 or 4/4 measures and
only plain, untied quarter and half notes with explicit stems. Even a
rest outside the selected pair makes the score ineligible.

```python
from sheet_music_omr.synthetic.member_contrasts import (
    bridge_context,
    member_contrasts,
)

context = bridge_context(score, first_measure=2)
editions = member_contrasts(score, first_measure=2)
```

The [symbolic edits](src/sheet_music_omr/synthetic/member_contrasts.py)
return lower then upper, each without and with a tie. A tied upper note
does not make the lower note a continuation. Compare `context.crossing`
and the rhythms between works, not between these four versions. See the
[self-authored example](tests/test_member_contrasts.py) and the
[practice requirements](docs/synthetic-protocol.md#cross-member-and-tie-within-a-work).
No engraving, training or change to the default generator occurs here.

#### Vary fingering coverage

For [mixed markings](docs/recognition-design.md#vary-marks-within-an-edition),
use the opt-in [fingering variants](src/sheet_music_omr/synthetic/injector.py).
This does not change the bulk sampler or its seeded output.

```python
variants = inject_fingering_variants(
    score, seed=seed, pattern="runs", staff=1, other_categories={"N3"},
)
```

Here only staff 1 gets new digits. Omit `staff` for both. Compare short
`runs` with `scattered` attacks at the same budget, or use `landings` for
single notes after written leaps of at least a fourth within a bar and
voice. `target` counts fingered heads across the piece, including native
ones. The generator may undershoot it. For example, a marked chord stays
untouched; a new stack can cover just the highest heads above staff 1 or
the lowest below staff 2. Check what the renderer actually printed.

Start with `primary`. When a single note receives a new digit, `omitted`
leaves it off and `replaced` changes its value. With two adjacent eligible
singles the generator reserves a blank: `moved` puts the same digit there
instead. Unavailable controls are `None`. Each result is a whole edition
with its own log. With the same seed, score and other categories, changing
the pattern or control leaves those other edits alone.

## User and primary journey

The user is the repository owner, who turns photographed pages of piano scores
into editable notation and reviews the result against the page. The intended
journey is:

1. A page photograph is divided into grand-staff systems.
2. A recognizer writes each system as a system document of the text format.
3. Tools validate the documents, assemble them into one score and convert it to
   MusicXML for editing.
4. The owner reviews the score against the page and corrects it.

The records here cover the text format, real-data alignment and splits, and the
requirements and evaluation protocols its tools and candidate recognizers must
meet. Recognizer training and workflow integration are later workstreams. Their
direction and research context are tracked in
[Issue #686](https://github.com/hcoona/three/issues/686), W1 text
representation in [Issue #1488](https://github.com/hcoona/three/issues/1488), W2
evaluation and baselines in
[Issue #1489](https://github.com/hcoona/three/issues/1489), W3 real-data
inventory and splits in
[Issue #1490](https://github.com/hcoona/three/issues/1490), W4 synthetic
training-data engine in
[Issue #1491](https://github.com/hcoona/three/issues/1491) (`#1493`–`#1496`),
W5 system detection and assembly in
[Issue #1497](https://github.com/hcoona/three/issues/1497), and W6 model
selection and training pilot in
[Issue #1498](https://github.com/hcoona/three/issues/1498) (with downstream W7
[Issue #1499](https://github.com/hcoona/three/issues/1499) and W8
[Issue #1500](https://github.com/hcoona/three/issues/1500)).

Text Score 2 is derived from the owner's as-printed text convention but is
specified anew, with a versioned normative grammar. It is the pilot baseline
representation. It is not a finding that it outperforms ABC, MusicXML or
another representation. That comparison needs model evidence that this project
does not yet produce.

## Records and authority

| Reader question                                                                 | Authority                                                                        |
| ------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| What must the format, its tools and their acceptance/baseline evidence achieve? | [Requirements](docs/requirements.md)                                             |
| What exactly is a valid system document or assembled score?                     | [Text Score 2 format](docs/text-format.md)                                       |
| How is a converter round trip compared and scored?                              | [Comparison protocol](docs/comparison-protocol.md)                               |
| How are real-data splits, system crops and recognizer baselines evaluated?      | [Evaluation and real-data alignment protocol](docs/evaluation-protocol.md)       |
| How are synthetic training pairs, Stage S3 gates and W5 detectors evaluated?    | [Synthetic data and system-detection protocol](docs/synthetic-protocol.md)       |
| How are W6 bulk crop datasets, clean model stacks and per-system runs governed? | [Training, bulk-packaging and page-detector protocol](docs/training-protocol.md) |
| How do we choose data, references and recognition experiments?                  | [Recognition design](docs/recognition-design.md)                                 |
| What does a valid reading guarantee about the paper and the editable score?     | [OMR models and checked design findings](docs/models/README.md)                  |
| How do I route a change or operate formal/baseline runs safely?                 | [Agent handoff](docs/agent-handoff.md)                                           |
| What work is currently authorized?                                              | Repository [Delivery Wave](../../../../docs/delivery-wave.md)                    |
| Where are progress, reviews and findings?                                       | The Issues above and their linked pull requests                                  |

The README owns purpose, user context, current status and routing. The
requirements own the obligations of the format, its tools and their acceptance
evidence. The format owns the grammar and semantics. None of these grants work
or replaces the accepted repository policies. The private inputs and accepted
transcriptions that acceptance uses stay private. The requirements state that
boundary in OMR-REQ-015.

## Record admission and maintenance

The project authors produce these records, and the repository owner maintains
them with the authors. Converter, validator and harness implementers and their
independent reviewers consume the requirements before choosing behavior or an
acceptance measure. Without them each implementation would invent its own
coverage and its own meaning of "no difference", and a result could be judged
against the tool that produced it. The requirements need their own carrier
because the Delivery Wave authorizes work only for a bounded time and is
deleted when accepted, and Issues carry progress rather than durable
obligations.

Project authors and the owner maintain the
[recognition design](docs/recognition-design.md) for implementers and
reviewers choosing between data, decoding and review interventions. The
format defines readings and the protocols define measurements; neither
explains when a better intermediate count can leave the pianist worse off.
Keep those cross-cutting trade-offs with the design as the alternatives
evolve, not in a new acceptance rule or a chronological work log.

The same implementers and reviewers consume the format as the single
definition of a valid document. Without it the validator, the converters and any
recognizer training data would disagree about validity, and round-trip results
would not be comparable. The format needs a separate carrier because it changes
through versioned grammar and semantic decisions that a reviewer checks against
the grammar, while the requirements change with acceptance obligations.
Merging them would bury the obligations in a reference text.

The round-trip harness implementers, their independent reviewers and W1
acceptance consume the comparison protocol, which fixes the comparison
dependencies, MuseScore 4 provenance bounds, inputs, element measure and
category assignment of every round-trip result. Without it
the harness would choose its own measure after seeing results. It needs its
own carrier because an accepted protocol must be fixed before formal acceptance
execution and changes under research-evidence review before formal acceptance
runs rely on it, independently of format and requirement changes. Issues carry
its results, not the protocol.

W2 and W3 implementers, their independent reviewers, and downstream W4 through
W8 workstreams consume the
[evaluation and real-data alignment protocol](docs/evaluation-protocol.md),
which fixes the unified `23`-piece alignment/split manifest schema, `92`-page
overlay QA and `14.0 px` system-crop rules, `B`-normalized per-category
recognition (`A`-class) and blind second-reader metrics, test-set touch ledger,
isolated `copista-28m` installation/execution bounds, and discrepancy logging
schema for formal baseline evidence and private-input operations. Without it,
splits, masks or thresholds could shift after inspecting recognizer outputs,
and noisy OMR predictions would collide with the W1 converter protocol's
fail-stop rules.

W4 and W5 implementers, their independent reviewers, and downstream W6 through
W8 training consumers use the
[synthetic data and system-detection protocol](docs/synthetic-protocol.md)
before installing external rendering/detector tools, fetching optional corpora,
running Stage S3 synthetic batches, or benchmarking blind system detectors on
staged facsimile pages. It needs a carrier distinct from `requirements.md` and
the closed W1/W2-W3 protocols because it binds engine-specific coordinate
scales, MEI/SVG round-trip gates, `rights_variant` and `TEST`-exclusion digest
and work-identity checks, offline `AGPL` CLI isolation, and the dedicated W4/W5
download and formal-run ledgers without altering the retired Stage S0
recognizer rules.

W6 and W4 bulk-packaging implementers, their independent reviewers, and
downstream W7 and W8 workstreams consume the
[training, bulk-packaging and page-detector protocol](docs/training-protocol.md)
before provisioning `w6-train-venv`, expanding `PDMX` intake, packaging `20k` /
`50k` system-crop and page-box datasets, running `TRAIN_DEV` per-system
`copista-28m` baselines, or executing later RTX 4090 Slice B training and
replay runs. Without a separate protocol carrier, canonical-work split seeds,
per-engine category supervision masks, pinned permissive model/processor
contracts, the pre-registered `4`-fold `TRAIN_DEV` partition, W7 sidecar fields,
and Slice A's dedicated download and run ledgers could drift across scripts or
contaminate `TEST` isolation.

Replacement coding agents and contributors consume the
[agent handoff](docs/agent-handoff.md) before modifying project files or
operating the harness across sessions. It owns change routing, prior formal-run
and external-state/ledger invariants, and ordered execution gates. Without it a
fresh session must reconstruct operational hazards and stop boundaries from
dozens of Issue comments and risks repeating environment stops, disturbing
preserved external runs, or bypassing required pre-conversion gates. It needs a
distinct carrier so this README stays a concise project overview while normative
requirements, grammar and comparison rules remain separate from operational
handoff routing.

Review execution, findings and chronological progress stay in Issues and pull
requests. When implementation or execution status changes, update this README
and the handoff rather than creating a progress ledger.
