# Training, Bulk-Packaging and Page-Detector Protocol

## Authority, scope and evidence boundaries

This record is the protocol that
[OMR-REQ-026 through OMR-REQ-031](requirements.md#pilot-dataset-packaging-clean-training-stack-and-per-system-baseline)
require for W6 ([Issue #1498](https://github.com/hcoona/three/issues/1498)) and
the W4 bulk system-crop packaging milestones
([Issue #1491](https://github.com/hcoona/three/issues/1491), with sub-issues
[Issue #1494](https://github.com/hcoona/three/issues/1494) W4b,
[Issue #1495](https://github.com/hcoona/three/issues/1495) W4c and
[Issue #1496](https://github.com/hcoona/three/issues/1496) W4d) originally
admitted under the retired W6 CPU Slice A grant
([PR #1766](https://github.com/hcoona/three/pull/1766), amended in
[PR #1769](https://github.com/hcoona/three/pull/1769); owner dispositions in
[#1498 comment 7141304639](https://github.com/hcoona/three/issues/1498#issuecomment-7141304639),
[#1498 comment 7145361970](https://github.com/hcoona/three/issues/1498#issuecomment-7145361970)
and
[#1491 comment 7141314149](https://github.com/hcoona/three/issues/1491#issuecomment-7141314149)).
Its consumers are W6 and W4 implementers, their independent reviewers, and
downstream W6 GPU Slice B, W7 ([Issue #1499](https://github.com/hcoona/three/issues/1499))
and W8 ([Issue #1500](https://github.com/hcoona/three/issues/1500)) workstreams.
This protocol does not itself grant work: execution requires an active
[Delivery Wave](../../../../../docs/delivery-wave.md) entry covering the
specific slice (W6 CPU Slice A `#1766`/`#1769` was retired in
[PR #1906](https://github.com/hcoona/three/pull/1906), and W6 GPU Slice B
`#1906`/`#1942` was accepted on completion in
[#1498 comment 7252156153](https://github.com/hcoona/three/issues/1498#issuecomment-7252156153)
and retired from `docs/delivery-wave.md`).

When authorized by an accepted [Delivery Wave](../../../../../docs/delivery-wave.md)
entry, this record governs:

- isolated `DOWNLOADS/w6-train-venv` CPU wheel and pinned permissive
  JSON/Jinja/text model-metadata provisioning (`trust_remote_code=False`, zero
  remote Python code fetches);
- expanded `permissive` W4a intake (`PDMX` expansion reusing the `60` admitted
  `OpenScore Lieder` scores), connected canonical-work `synth_train` /
  `synth_val` quota splitting, source-measure repetition accounting, and
  **`20,000`-crop** / **`50,000`-crop** `Tier R` `14.0 px` crop + co-warped
  `system`/`measure` page-box dataset packaging;
- strictly `Apache-2.0`, `MIT` or `BSD-3-Clause` external model contracts,
  spatial-resolution mechanics and CPU tiny-model smoke checks for **Arm
  A** (`Qwen3-VL-2B/4B-Instruct`, `Qwen3.5-2B`, `PaddleOCR-VL-1.6`), **Arm B**
  (`timm/convnext_tiny` `stride 8 + 16` and `zenosai/MonkeyOCRv2-S` +
  autoregressive `Text Score 2` decoder) and the **2-class (`system`,
  `measure`) page detector** (`D-FINE Small` and `RT-DETRv2-R18`);
- per-measure and per-system capped `Text Score 2` decoding validated through
  `parser.py`, `semantics.py` and `assembly.py` prefix/boundary rules,
  pre-registered `4`-fold plate-group-disjoint `TRAIN_DEV` real validation and
  nested out-of-fold calibration, W7 sidecar (`omr-w7-sidecar-v1`) + aligned
  real-data `omr-discrepancy-log-v1` emission, and Slice B's pre-registered
  paired local-only replay and frozen-`TEST` evaluation rules;
- the single-worker offline `TRAIN_DEV`-only zero-training
  `copista-28m@44464d1` per-system crop baseline (`0` `TEST` touches); and
- persistent non-resettable Slice A download, disk and run ledgers, stop
  conditions and cleanup rules.

Every statement below distinguishes **source findings** (verified against
immutable public repositories or repository commits), **runtime observations**
(measured in earlier accepted runs), **inferences**, and **hypotheses**:

- Per [OMR-REQ-014](requirements.md#omr-req-014-evidence-separation), Slice A
  dataset statistics, tokenizer/processor grid lengths and tiny-model
  CPU smoke checks establish pipeline contract compliance and sizing only — not
  trained recognizer accuracy, CUDA VRAM consumption on `24 GB` hardware or
  sim-to-real transfer (measured in GPU Slice B). Similarly, the
  `copista-28m@44464d1` per-system run measures a baseline for that pinned
  reader and `comb_dp_blind` crop pipeline on `TRAIN_DEV` (`69` pages), not an
  off-the-shelf ceiling.
- Public document-OCR leaderboard scores (`OCRBench`, `OmniDocBench`) are
  source-reported observations on text/formula/table benchmarks; whether dense
  document pretraining improves or hinders polyphonic music notation (and
  whether `448x448` tile seams or `48 px` pooling degrade staff/accidental
  reading) are **inferences and hypotheses** tested on identical splits in
  Slice B where candidates are admitted.
- Per [OMR-REQ-015](requirements.md#omr-req-015-privacy-and-fixture-provenance),
  private paths, piece/book titles and copyrighted score material remain strictly
  local and read-only; public reports carry only aggregate metrics,
  `rights_variant` counts, plate-group IDs (`G1`–`G7`), book-cohort labels
  (`book1`, `book2`, `g7`) and anonymized batch IDs (`gold-01`–`gold-23`).

## Planned container and single-worker baseline views

```mermaid
flowchart TB
  subgraph Repo["Repository uv Workspace (Python 3.14, first-party GPL-3.0-or-later)"]
    Pack["Planned W4a/W4d Bulk Packager & Work-Group Splitter"]
    TrainPkg["Planned sheet_music_omr.training (Arm A / Arm B / D-FINE)"]
    DecodeCal["Planned Constrained Decoder, Nested 4-Fold Calibrator & W7 Sidecar"]
    CopCrop["Planned Per-System copista-28m Adapter & System-Partitioned Scorer"]
  end
  subgraph OutTree["Out-of-Worktree Environments, Ledgers & Artifacts"]
    Archives["Staged PDMX.csv + mxl.tar.gz + Admitted 60 Lieder Scores"]
    RenderEnv["Host MuseScore 4.x CLI + Offline w4-synth-venv (Verovio 6.4.1)"]
    W6Venv["DOWNLOADS/w6-train-venv + w6-model-meta (Apache-2.0/MIT/BSD-3)"]
    CopVenv["DOWNLOADS/w2-copista-venv (1 persistent unshare -rn worker / run)"]
    Datasets["RUNS/w6-slice-a-*/datasets/{w6-crops-20k,w6-crops-50k}"]
    TrainDev["Attested TRAIN_DEV Allowlist (16 pieces, 69 pages; 0 TEST files)"]
    Ledgers["w6-slice-a-download-ledger.json (15 GB) + w6-slice-a-run-ledger.jsonl"]
  end
  Archives -->|read-only| Pack --> RenderEnv --> Datasets
  Datasets --> TrainPkg --> W6Venv
  TrainPkg --> DecodeCal
  TrainDev -->|read-only, offline| CopCrop --> CopVenv
  Ledgers --> W6Venv & Datasets & CopCrop
```

```mermaid
sequenceDiagram
  participant CLI as Planned run-copista-per-system
  participant Ledger as w6-slice-a-run-ledger.jsonl
  participant NetNS as 1 Persistent unshare -rn Worker
  participant Val as Candidate XML Merge + W2 Scorer
  CLI->>CLI: Check clean git tree & worktree confinement (0 data/locator files opened)
  CLI->>Ledger: Lock + reserve 1 invocation slot before opening any locator or private file
  CLI->>CLI: Verify symlink-free 102-leaf TRAIN_DEV allowlist & portable aggregate SHA-256
  CLI->>NetNS: Spawn unshare -rn copista-28m batch worker with 300s/page heartbeat
  NetNS-->>CLI: Return per-crop XMLs + posteriors (or killpg -> 124 on stall) & clean scratch
  CLI->>Val: Map blind crops to oracle systems; align strictly within each system's measures
  Val-->>CLI: TRAIN_DEV parse-survival, Layer-1 A-error & second-reader baseline
  CLI->>Ledger: Settle 1 invocation record & scrub local output paths
  Note over CLI: Separate scan-public-report verifies 23-identity OMR-REQ-015 privacy.scan before publication
```

## Environment, isolated provisioning and mutable-source rechecks

1. **Committed asset lock and two-phase metered provisioning (`setup-w6-slice-a`):**
    - Before any formal Slice A run executes, the Slice A implementation commits
      a reviewed lock module (`src/sheet_music_omr/training/asset_locks.py`,
      analogous to `evaluation/wheel_lock.py` and `synthetic/ledgers.py`)
      pinning: (a) exact wheel URLs (from PyPI and PyTorch's official CPU wheel
      index `https://download.pytorch.org/whl/cpu`), byte sizes, `SHA-256`
      digests and package license provenance satisfying
      [OMR-REQ-027](requirements.md#omr-req-027-clean-permissive-recognizer-and-page-detector-model-stack)
      (enforced via `asset_locks.py:verify_lock_licenses`) for
      `DOWNLOADS/w6-train-venv`, covering the accepted Wave's named packages
      and required transitive Python/native wheels (`torch`, `torchvision`
      code-only without `COCO_V1` checkpoints, `scipy`, `timm`,
      `transformers >= 5.24.1`, `peft`, `accelerate`, `safetensors`,
      `datasets`, `tokenizers`, `sentencepiece`, `numpy`, `pillow`, `regex`,
      `pyarrow`, `hf-xet` and pure-Python helpers), and (b) exact per-file
      byte sizes, Git blob OIDs and `SHA-256` digests for the W6 model
      metadata files listed below under
      [OMR-REQ-027](requirements.md#omr-req-027-clean-permissive-recognizer-and-page-detector-model-stack).
      Missing or drifted lock entries abort fail-closed.
    - **Phase 1 (`setup-w6-slice-a`, zero private inputs, zero remote `.py`
      files):** installs locked CPU wheels into `DOWNLOADS/w6-train-venv` and
      fetches **only** pinned non-code metadata files (`config.json`,
      `preprocessor_config.json`, `video_preprocessor_config.json`,
      `processor_config.json`, `tokenizer.json`, `tokenizer_model` /
      `tokenizer.model`, `tokenizer_config.json`, `merges.txt`, `vocab.json`,
      `special_tokens_map.json`, `added_tokens.json`, `chat_template.json` /
      `chat_template.jinja`, `generation_config.json`, `README.md` and
      `LICENSE` where present) into `DOWNLOADS/w6-model-meta/<slug>@<sha10>/`.
      Every loader enforces `trust_remote_code=False`: `transformers >= 5.24.1`
      provides native first-party implementations for `qwen3_vl`, `qwen3_5`,
      `paddleocr_vl`, `d_fine` and `rt_detr_v2` (source finding in
      `huggingface/transformers@v5.24.1` `src/transformers/models/`), `timm`
      provides `convnext_tiny`, and `MonkeyOCRv2VisionTransformer` is
      implemented as a first-party repository PyTorch module consuming only
      `MonkeyOCRv2-S`'s `config.json` (`773` bytes) and
      `preprocessor_config.json` (`452` bytes). Zero `.safetensors`/`.bin`
      foundation checkpoints are downloaded in Slice A.
    - **Slice B CUDA wheel & `.safetensors` checkpoint locks (`setup-w6-slice-b`,
      [OMR-REQ-027](requirements.md#omr-req-027-clean-permissive-recognizer-and-page-detector-model-stack),
      [OMR-REQ-031](requirements.md#omr-req-031-slice-b-gpu-training-replay-and-single-test-pass)):**
      `asset_locks.py` additionally commits `W6_GPU_LINUX_X86_64_WHEELS` (`73`
      hash-locked Python `3.14` `x86_64` wheels: the `52` shared permissive
      non-PyTorch wheels from `W6_LINUX_X86_64_WHEELS` reused at `0` new bytes,
      plus `torch==2.15.0+cu132`, `torchvision==0.29.2+cu132`, `triton==3.9.0`
      `MIT`, `cuda-bindings==13.5.0` / `cuda-pathfinder==1.9.1` `Apache-2.0`,
      and the `16` `cuda-toolkit==13.2.2` / `nvidia-*` CUDA `13.2` runtime
      library wheels carrying `LicenseRef-NVIDIA-Proprietary` for local
      non-redistributed GPU execution) and `W6_MODEL_WEIGHT_LOCKS` (exact byte
      sizes, Git OIDs, and `SHA-256` digests for the `.safetensors` and
      `model.safetensors.index.json` artifacts of all `8` pinned `Apache-2.0`
      models, strictly rejecting `.py`, `.bin`, `.pt`, `.pth`, `.ckpt`, and
      `.onnx` artifacts). `setup-w6-slice-b` verifies the `7` carried-forward
      W1–Slice A campaign ledgers read-only by `SHA-256`, optional
      `w6-slice-a-package-formal-6` dataset digests and portable `102`-leaf
      `--traindev-root`, fetches uncached wheels and `.safetensors` files under
      `DOWNLOADS/w6-slice-b-download-ledger.json` (`60 GB` payload cap), stages
      verified metadata alongside `.safetensors` in
      `DOWNLOADS/w6-model-weights/<slug>/`, installs `DOWNLOADS/w6-gpu-venv`
      offline (`--no-index --no-deps`), and verifies exact package versions and
      `torch.cuda.is_available() == True` on the local RTX 4090.
    - **Native checkpoint loading and Arm A position-scoped BPE masking (source
      findings):**
        - `PaddlePaddle/PaddleOCR-VL-1.6@132c45f52c` strips `auto_map` entries in
          memory and instantiates native `transformers==5.24.1`
          `PaddleOCRVLConfig`, `PaddleOCRVLForConditionalGeneration` (which maps
          `mlp_AR -> model.projector`, `visual -> model.visual` and `model ->
model.language_model` via `conversion_mapping.py#L1066-L1073`), and
          `PaddleOCRVLProcessor` with `trust_remote_code=False`.
        - `zenosai/MonkeyOCRv2-S@8efa4f856a` loads all `88` tensors strictly
          (`strict=True`) into first-party `MonkeyOCRv2VisionTrunk` (`models.py`,
          matching upstream `Apache-2.0` `Yuliang-Liu/MonkeyOCRv2@da96afede9`
          `modeling_monkeyocrv2_encoder.py`: CLIP mean/std normalization,
          `patch_embed.patchifier.{proj,norm}`, `RMSNorm(eps=1e-5)`, `2D`
          `VisionRotaryEmbedding` in `2x2` merge order, `SwiGLUFFN`
          `fc1`/`fc2`/`fc3`, native PyTorch SDPA, `post_trunk_norm`, and
          `unpermute_spatial_merge_2x2` to `[B, H/14, W/14, 384]`), and
          `timm/convnext_tiny.fb_in22k_ft_in1k@bc48a87f11` loads via `timm`
          `pretrained_cfg_overlay={"file": ...}` with ImageNet normalization.
        - Because pretrained Arm A BPE vocabularies share `<` and `cle` across
          header `clefs:` and mid-score `<clef`, Slice B Arm A training
          (`allow_position_bpe_mask=True`) masks the first disambiguating BPE
          continuations of Verovio's `5` disabled categories strictly at body/tag
          positions outside quoted string literals (`apply_position_scoped_bpe_verovio_mask`),
          so Arm A trains across both `MuseScore` and `Verovio` crops on
          `w6-crops-20k` (`18,000` crops) and `w6-crops-50k` (`45,004` crops)
          with balanced `MuseScore` interleaving and zero negative gradient on
          disabled categories.
2. **Pinned external model and license registry (source findings verified at
   immutable commits on `2026-11-24`):**

    | Slot & role                       | Hugging Face repo & commit SHA                                                     | Code & weight license provenance (source findings)                                                                                                                         | Verified config & offline processor mechanics (source findings)                                                                                                                                                                                |
    | --------------------------------- | ---------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
    | **Arm A control**                 | `Qwen/Qwen3-VL-2B-Instruct` (`89644892e4d85e24eaac8bacfd4f463576704203`)           | `Apache-2.0` (`README.md` `license: apache-2.0`; upstream `QwenLM/Qwen3-VL` `LICENSE`).                                                                                    | Native `Qwen3VLForConditionalGeneration` + `Qwen2VLImageProcessor` (`chat_template.json`, `tokenizer.json` `7,032,403` B); `patch_size=16`, `spatial_merge_size=2` (`32x32 px`/token), `deepstack_visual_indexes=[5,11,17]`.                   |
    | **Arm A capacity option**         | `Qwen/Qwen3-VL-4B-Instruct` (`ebb281ec70b05090aa6165b016eac8ec08e71b17`)           | `Apache-2.0` (`README.md` `license: apache-2.0`; upstream `QwenLM/Qwen3-VL` `LICENSE`).                                                                                    | Identical `qwen3_vl` processor/tokenizer metadata; reserved for Slice B capacity comparison.                                                                                                                                                   |
    | **Arm A generational challenger** | `Qwen/Qwen3.5-2B` (`15852e8c16360a2fea060d615a32b45270f8a8fc`)                     | `Apache-2.0` (in-repo `LICENSE` blob `f938136e3a`, `11,544` B).                                                                                                            | Native `Qwen3_5ForConditionalGeneration` (`chat_template.jinja`, `tokenizer.json` `12,807,982` B); `16 -> 32 px` dynamic grid (`deepstack_visual_indexes=[]`); run with `enable_thinking=False`.                                               |
    | **Arm A OCR-grid challenger**     | `PaddlePaddle/PaddleOCR-VL-1.6` (`132c45f52c0a26ed5a6b2f6bd8e3985794cc27dd`)       | `Apache-2.0` (in-repo `LICENSE` blob `0491a00e80`, `11,376` B).                                                                                                            | Native `transformers >= 5.24.1` `PaddleOCRVLForConditionalGeneration` + `PaddleOCRVLProcessor` (`trust_remote_code=False`, stripping `auto_map` to native classes); `14 -> 28 px`/token, `max_pixels=1,003,520`.                               |
    | **Arm B CNN control**             | `timm/convnext_tiny.fb_in22k_ft_in1k` (`bc48a87f119bae1b06418f5340bfa97ef75d4609`) | `Apache-2.0` (`README.md` `license: apache-2.0`; `huggingface/pytorch-image-models@v1.0.31` `LICENSE`).                                                                    | Native `timm` `convnext_tiny` (`config.json` `666` B); `features_only=True, out_indices=(1, 2)` exposes `stride 8` (`192`-ch) and `stride 16` (`384`-ch) stages (`timm/models/convnext.py#L400-L464`).                                         |
    | **Arm B doc-encoder challenger**  | `zenosai/MonkeyOCRv2-S` (`8efa4f856af5d38030d83565c8a79b36e5454ce7`)               | `Apache-2.0` (`README.md` `license: apache-2.0`; `Yuliang-Liu/MonkeyOCRv2@da96afede9` `LICENSE` explicitly grants `Apache-2.0` over code and encoder/Parsing/Und weights). | `config.json` (`773` B): `embed_dim=384`, `num_hidden_layers=12`, `num_attention_heads=6`, `intermediate_size=1536`, `patch_size=14`, `spatial_merge_size=2`; `2x2` block-ordered trunk states unpermuted to `[H/14, W/14, 384]` raster order. |
    | **Page detector primary**         | `ustc-community/dfine-small-coco` (`f79e65b5fbb33ceb9d3ebba042955d7410c608f8`)     | `Apache-2.0` (`README.md` `license: apache-2.0`; upstream `Peterande/D-FINE` `LICENSE`).                                                                                   | Native `DFineForObjectDetection` + `RTDetrImageProcessor`; stock `640x640` overridden by proposed `do_pad=False` stride-`32`-aligned aspect-preserving `{"height":H_32,"width":W_32}` (`L=1024`, `1280` in Slice B).                           |
    | **Page detector control**         | `PekingU/rtdetr_v2_r18vd` (`5650961749fa93567c0d46fc7f43ea4f9e914107`)             | `Apache-2.0` (`README.md` `license: apache-2.0`; upstream `lyuwenyu/RT-DETR` `LICENSE`).                                                                                   | Native `RtDetrV2ForObjectDetection` + `RTDetrImageProcessor` under the identical `do_pad=False` stride-`32`-aligned `{"height":H_32,"width":W_32}` override.                                                                                   |

3. **Explicitly excluded external models and weights:**
    - License exclusions (source findings): `rokotmidi/rokot-omr-2b@7add305`
      (`CC-BY-NC-4.0`), `facebookresearch/ConvNeXt-V2@main` pretrained weights
      (`CC-BY-NC-4.0` in `README.md#L96-L97`), `btrkeks/transcoda@d4e2e68`
      (`AGPL-3.0` code; `btrkeks/transcoda-v2.1@6a46a8c` `CC-BY-NC-4.0` weights
      and `btrkeks/transcoda-59M-zeroshot-v1@b529f8a` `CC-BY-4.0` weights),
      `ultralytics` (`AGPL-3.0`), `SoMarkAI/OXR-1.0` (`SoMarkAI/OXR@main`
      `LICENSE#L11-L50`: `$2M` funding/revenue cap + attribution termination),
      `facebookresearch/dinov3@main` (`LICENSE.md#L22-L36` custom DINOv3
      license), `apple/aimv2-large-patch14-native` (Apple AMLR) and
      `nvidia/C-RADIOv3-B` (NVIDIA Open Model license).
    - Spatial-geometry exclusions (source findings + domain inferences):
      `OpenGVLab/InternVL3_5-2B` (`448x448` tile splitting in
      `preprocessor_config.json`, inferred to bisect horizontal staff lines,
      beams and slurs at tile seams) and `google/gemma-4-E2B-it@4adf15748d`
      (`Apache-2.0`, `16 px` patches with `3x3` pooling = `48x48 px/token` in
      `config.json`, inferred to under-resolve `2`–`5 px` staccato dots,
      accidentals and fingering digits).
4. **Mutable-source recheck gate:**
    - Host `MuseScore 4.x` (`GPL-3.0` CLI) and `w4-synth-venv` (`Verovio 6.x`,
      `LGPL-3.0-only`) follow the renderer mutable-source recheck rules in
      [synthetic-protocol.md](synthetic-protocol.md#environment-tool-isolation-and-mutable-source-rechecks).
    - Cached `DOWNLOADS/w2-copista-venv` and `w2-copista-cache` follow the
      `copisteria` / `copista-28m` mutable-source recheck in
      [evaluation-protocol.md](evaluation-protocol.md#evidence-limits-and-source-basis),
      and W6 preflight additionally verifies the cached `copisteria@2be4a9d8`
      archive digest, `copista-28m@44464d1` LFS checkpoint digests and locked
      `w2-copista-venv` wheel digests before any `TRAIN_DEV` per-system run,
      blocking formal `TRAIN_DEV` runs fail-closed until any drift passes
      accepted license and interface rechecks.
    - For W6 assets (`w6-train-venv` wheels and `w6-model-meta` files),
      preflight verifies every wheel and metadata file against `asset_locks.py`.
      Any drift runs automated license verification (`Apache-2.0`, `MIT` or
      `BSD-3-Clause` for W6 models/metadata; permissive non-strong-copyleft,
      non-NC, non-revenue-restricted as listed in item 1 for library wheels) and
      synthetic-fixture processor/model interface checks, writes a structured
      recheck artifact, and **blocks formal runs fail-closed** until that
      artifact passes independent `research-evidence-review` and is accepted on
      `main`.

## Expanded W4a intake, canonical-work split and 20k/50k crop packaging

1. **Expanded `permissive` intake (`0` new corpus download bytes):**
    - Reuses the `60` `OpenScore Lieder` `v3.0.0` (`CC0-1.0`) piano scores
      already admitted in `w4-w5-formal-2` (`#1491 comment 7130836402`) without
      adding new Lieder extracts, and streams additional `PDMX` candidates from
      staged `PDMX.csv` and `mxl.tar.gz` (`no_license_conflict == True`,
      `CC0-1.0` or Public Domain Mark, deduplicated, single two-staff piano
      part, passing `screen.py`, `music21` parse, `Text Score 2` round-trip and
      fail-closed `TEST` exclusion against `test-exclusion.json` `SHA-256`
      `65a798c51095c8cd6f37374428e6e9a39cba7954d33fe047b49959f87538a80b` and
      non-notation work identities — applying the same reviewed composer
      transliteration alias map in **both** W4a `TEST`-exclusion matching/audit
      and split grouping, covered by a Slice A regression test with an aliased
      surname, distinct byte digest and matching catalogue ID) targeting
      **`2,500`–`5,000` total admitted `permissive` scores** (or exhausting
      eligible archive candidates if fewer pass, reporting exact funnel and
      rejection counts).
    - **Conditional reuse rationale (inference from `w4-w5-formal-2` runtime
      observations):** `w4-w5-formal-2`'s `440` scores held `14,907` measures;
      under `~4.6` measures/crop, `50,000` crops from `440` scores would imply
      `~15x` mean appearances per source measure before renderer gate drops
      (`37 / 84` MuseScore and `54 / 84` Verovio in `w4-w5-formal-2`). Because
      admitted scores vary in length and gate survival, realized measure reuse
      is not assumed from score count alone and is measured directly via
      per-measure repetition quantiles (`p50`, `p90`, `p99`, `max`).
2. **Composer-scoped alias canonicalization, pre-split rejection and
   deterministic quota split:**
    - Before any W4b annotation injection, W4c layout sampling or split
      assignment, all candidate scores have their composer surnames normalized
      through the shared reviewed transliteration alias map
      (`Tschaikowsky`/`Chaikovsky` -> `tchaikovsky`,
      `Rachmaninoff`/`Rakhmaninov` -> `rachmaninoff`, `Scriabine`/`Skryabin` ->
      `scriabin`, `Moussorgsky` -> `mussorgsky`, `Prokofieff` -> `prokofiev`,
      `Schostakowitsch` -> `shostakovich`, plus Unicode diacritic folding).
      **All** ambiguous or composer-local catalogue prefixes — including `K.`
      (Mozart Köchel vs. Scarlatti Kirkpatrick), `L.` (Scarlatti Longo vs.
      Debussy Lesure), `D.`, `S.`, `H.`, `Op.`, `WoO` and `No.` — are scoped
      strictly as `(canonical_composer, cat_norm)` and never override composer
      metadata; single-composer prefixes (`BWV` = `bach`, `KV` = `mozart`,
      `Hob.` = `haydn`, `Sz.` = `bartok`, `RV` = `vivaldi`, `HWV` = `Händel`)
      require corroborating matching/compatible composer metadata. **Any**
      candidate with generic/uninformative composer identity (`anonymous`,
      `traditional`, `various`, single-initial) **or** contradictory
      composer+prefix metadata (e.g., `"Beethoven, Hob. XVI:52"`) is **rejected
      fail-closed before admission** under
      [OMR-REQ-021](requirements.md#omr-req-021-rights-segregated-symbolic-intake-and-test-exclusion)
      so it enters **neither** `synth_train` **nor** `synth_val` (cannot leak an
      unattributed or misattributed edition across splits; verified by Slice A
      regression tests).
    - Admitted canonical-composer buckets (and connected work groups within each
      composer) are partitioned deterministically by
      `SHA-256("omr-w6-synth-split-v1:" + canonical_composer)` greedy quota
      assignment to `synth_val` (target `10%` of works/scores; stopping
      fail-closed before rendering if `synth_val` cannot reach `>= 150` distinct
      canonical works when total works `>= 1,500`, or `>= 10` works on smaller
      fixture runs) and `synth_train` (target `90%`). Neither composer-spelling
      variants (`Tchaikovsky` vs. `Tschaikowsky`), translated-title aliases
      (`Moonlight Sonata` vs. `Mondscheinsonate`), nor Scarlatti dual-catalogue
      editions (`Scarlatti K. 1` vs. `Scarlatti L. 366`) cross splits, while
      `Mozart K. 1` and distinct composers sharing `Op. 2` remain separate
      (verified by Slice A regression tests in both `TEST`-exclusion matching
      and split grouping). Realized composer, work, score and measure split
      proportions are reported.
3. **Engine routing, logit-masked category supervision and packaged milestones:**
    - In `w4-w5-formal-2`, `Verovio 6.4.1`'s symbolic gate disabled `5`
      categories (`mid-score clef change` per `renderers.py:_has_midscore_clef`
      — mandatory measure-1 `G2`/`F4` header clefs remain enabled — plus
      `cross_staff`, `grace`, `hairpin` and `ottava`). Scores containing or
      injected with any of those `5` categories, or carrying W1 supplementary
      facets unchecked by MEI, route exclusively to `MuseScore 4.x`; scores
      verified free of those `5` categories and unchecked facets may render
      through either `MuseScore 4.x` or `Verovio 6.x` (subject to
      [OMR-REQ-023](requirements.md#omr-req-023-dual-engine-layout-rendering-and-round-trip-label-gates)).
    - **How `category_supervision_mask` eliminates negative supervision in
      full-sequence training:** each row records `category_supervision_mask`
      (`dict[str, bool]`, setting Verovio's `5` disabled categories `false` on
      Verovio rows and `true` on MuseScore rows). During sequence cross-entropy
      loss computation on any row where `category_supervision_mask[cat] ==
False`, the token vocabulary IDs exclusively encoding `cat` (`8va`/`8vb`/
      `15ma` tokens, hairpin wedge tokens, `grace` markers, cross-staff voice
      specifiers, and mid-score clef-change tokens; rows where a shared subword
      cannot be isolated in an Arm A BPE vocabulary instead exclude Verovio rows
      from sequence recognizer loss and use them only for page-detector training
      or unmasked categories) have their logits set to `-inf` in the softmax
      denominator before log-softmax, so **zero negative gradient** is applied
      to disabled-category continuations on Verovio rows while `MuseScore` rows
      supervise the full `27`-category softmax; `category_supervision_mask`
      likewise excludes Verovio rows from those `5` categories' validation
      denominators.
    - Every packaged crop row (`omr-w6-crop-dataset-v1` JSONL under
      `RUN/datasets/<milestone>/<split>/`) records `sample_id`, `variant_id`,
      `system_index` (`0 .. expected_systems - 1`), `expected_systems` (`int >=
1`), `is_final_system` (`bool`), `page_id`, `source_id`, `work_group_id`,
      `rights_variant` (`"permissive"`), `split` (`"synth_train"` |
      `"synth_val"`), `engine`, `seed`, `plate_group` (`G1`–`G7`),
      `crop_relpath`, `crop_width`, `crop_height`, `staff_space_px` (`14.0`),
      `carry_in_text`, `incoming_header_state_text` (`empty` on `system_index == 0`, and prior
      system's end `(key, meter, clefs)` header lines for `system_index > 0`),
      `page_system_tuple` (`(page_number, system_number)` `1`-based caller
      coordinates), `target_text_v2`, `present_categories`,
      `category_supervision_mask`, and `sha256`.
    - Every rendered `Tier R` page also writes a `omr-w6-page-boxes-v1` row
      recording exact page raster `(page_width_px, page_height_px)` alongside
      co-warped `system` (`class 0`) and `measure` (`class 1`) boxes in exact
      pixel `[x0, y0, x1, y1]` and normalized `[cx, cy, w, h]` (relative to
      `(page_width_px, page_height_px)`).
    - **Milestones and complete-sequence boundaries:** `w6-crops-20k` (`>=
18,000` `synth_train` + `>= 2,000` `synth_val` crops) and `w6-crops-50k`
      (`>= 45,000` `synth_train` + `>= 5,000` `synth_val` crops). Every split
      and any deterministic prefix shard (`w6-crops-20k` sliced from
      `w6-crops-50k`) cuts **strictly at complete `variant_id` boundaries**
      (`0 .. expected_systems - 1` contiguous and complete, never mid-piece),
      and blind validation rejects any incomplete `variant_id` sequence
      fail-closed before scoring. Both milestones report realized
      work/score/measure split counts, repetition quantiles (`p50`, `p90`,
      `p99`, `max`), per-category positive counts, and exact visual-grid +
      target-token length quantiles under each pinned tokenizer/processor.
    - **Targeted `MuseScore 4.x` full-category milestone augmentation (`package-w6-musescore-supplement --base-run-dir`):**
      when a configured `--musescore-page-cap` bounds host `MuseScore` volume in
      an initial `package-w6-crops` run (runtime observation in
      [`w6-slice-a-package-formal-4`](https://github.com/hcoona/three/issues/1498#issuecomment-7173082854),
      `w6-packaging.json` `SHA-256`
      `260b461d20c7647415d60f9fb3f025fc33b290cf7a92ef7c4d7db85bcc9f22c3`,
      where `--musescore-page-cap 50` left the `6` `Verovio`-disabled/unchecked
      categories near zero in `synth_train`),
      `package-w6-musescore-supplement` takes an attested completed sibling
      `w6-slice-a-*` `--base-run-dir` (`0` new Phase-1 downloads, reading raw
      bytes and verifying all `7` pinned base manifest `SHA-256` digests before
      parsing any metadata or opening any score/PNG file, and verifying every
      reused crop PNG and page PNG before linking), checks `canonical_root`
      confinement under the canonical synthetic `runs` root, re-audits `0`
      `TEST` overlap against `test-exclusion.json` and `test-status` **before**
      opening any score notation, and reproduces and verifies the base run's
      exact `split_admitted_sources_by_composer` partition against both
      `w6-packaging.json` and the base `w6-crops-50k` manifests so `synth_train`
      and `synth_val` composer/work/score assignments remain identical with zero
      cross-split leakage. Within each split, scores carrying native
      `Verovio`-disabled/unchecked or low-support notation are partitioned into
      `7` disjoint rarity buckets (`0: tremolo`, `1: cross_staff`, `2:
ornament`, `3: grace`, `4: ottava`, `5: hairpin`, `6: mid-score clef change`,
      sorted deterministically by `source_id` within each bucket) and
      interleaved `1:1:1:1:1:1:1` across buckets and rounds under seed domain
      `"omr-w6-ms-supplement-v1:{round_index}:{canonical_v2_sha256}"` (disjoint
      from `"omr-w6-variant-v1:"` so `variant_id`s never collide with the base
      run). Supplement variants disable synthetic `N5` pedal injection while
      preserving native `pedal` (**inference**: avoids avoidable `MuseScore`
      round-trip rejections given the runtime observation in
      [`w6-slice-a-package-formal-4`](https://github.com/hcoona/three/issues/1498#issuecomment-7173082854)
      of a `47.62%` `MuseScore` `pedal` round-trip drop rate versus a `0.00%`
      `Verovio` `pedal` round-trip drop rate and `35,401` `synth_train` +
      `3,593` `synth_val` `pedal`-positive crops already present in
      `w6-crops-50k`), and execute on public `permissive` synthetic scores
      through the `SHA-256`-verified host `MuseScore 4.x` CLI under its local
      batch lock per [synthetic-protocol.md](synthetic-protocol.md) lines
      `125`–`129` (aborting fail-closed via `StopConditionError` on batch worker
      timeout). After
      rendering `>= 2,700` `synth_train` and `>= 300` `synth_val` complete
      `MuseScore` crops on `--formal` and verifying realized positive coverage
      across all `7` rarity-bucket categories in the supplement, the packager
      prepends those complete `MuseScore` variants before the verified base
      `w6-crops-50k` variants, slices complete-variant prefixes at the exact
      authorized `w6-crops-50k` (`45,000` `synth_train` / `5,000` `synth_val`)
      and `w6-crops-20k` (`18,000` `synth_train` / `2,000` `synth_val`) targets
      (allowing overshoot only to finish the last complete variant, and
      hardlinking selected base PNG assets on the canonical `runs` filesystem
      with unique-inode physical disk accounting under the `100 GB` cap),
      verifies realized positive coverage (`>= 1` crop in both splits) across
      all `27` `CONTENT_CATEGORIES` in both published milestones on `--formal`,
      and writes refreshed `w6-crops-20k` and `w6-crops-50k` manifests and
      `summary.json` files.

## Training, detector and constrained-decoding contracts

1. **Arm A (Small VLM SFT/LoRA — Slice A harness, GPU training in
   Slice B):**
    - Prompt, `carry_in` and `incoming_header_state` contract: because
      `Text Score 2` `CarryState` omits `key`, `meter` and `clefs` while
      `assembly.py` requires subsequent systems' headers to match the preceding
      system's end state (even when printed systems omit an unchanged time
      signature), teacher-forced training (`synth_train` and `REAL_TRAIN`)
      supplies deterministic `page_system_tuple` (`page P`, `system S` from the
      caller's page and crop order), ground-truth `carry_in_text` and
      `incoming_header_state_text` (empty on `system 0`, prior system's end
      `(key, meter, clefs)` thereafter) alongside the aspect-preserving `14.0
px` system crop image (`enable_thinking = False` on `Qwen3.5-2B`). During
      **blind held-out evaluation** (`synth_val` end-to-end, `REAL_VAL`, and
      Slice B `TEST`), every system receives its caller-known `page_system_tuple`
      (`(page_number, system_number)`), system `0` starts with initial empty
      `carry_in` and empty `incoming_header_state_text`, and each system `s > 0`
      receives **both** the predicted `carry_out_text` **and** the predicted end
      `(key, meter, clefs)` `incoming_header_state_text` derived from accepted
      system `s - 1`
      (tested in Slice A across a system break where `meter` is not reprinted on
      the page); if system `s - 1` abstained (`valid = false`), **remaining
      systems `s .. S - 1` of that piece fail closed immediately with `valid =
false, abstention_reason = "upstream_carry_gap"`**. Any diagnostic run
      using oracle `carry_in_text` / `incoming_header_state_text` is labeled
      `"oracle_carry_conditioned"` and never used for gate claims. (Arm B obeys
      this identical prompt state rule.)
    - Proposed Slice B starting recipe (exercised structurally in Slice A on
      tiny random-init `Qwen3VLConfig`, `Qwen3_5Config` and `PaddleOCRVLConfig`
      CPU smoke fixtures): `bf16` LoRA (`r = 32, alpha = 64`), sequence packing
      disabled so image token grids are never truncated, with vision-tower LoRA
      toggled in Slice B if small-symbol recall lags.
2. **Arm B (`~30M–60M` Rectangular Vision Encoder + Autoregressive Decoder):**
    - `convnext_tiny` control: extracts `stride 8` (`H/8 x W/8 x 192`) and
      `stride 16` (`H/16 x W/16 x 384`) feature maps, comparing `stride 16`
      alone against `stride 16` fused with `stride 8` lateral detail plus 2D
      sinusoidal row/column positional encodings in raster `(row-major)` order.
    - `MonkeyOCRv2-S` challenger: first-party `12`-layer, `384`-dim, `6`-head
      `patch-14` ViT trunk matching `zenosai/MonkeyOCRv2-S@8efa4f856a`
      `config.json`; explicitly unpermutes its `spatial_merge_size = 2` (`2x2`
      block-grouped) token sequence back to canonical `[H/14, W/14, 384]`
      row-major raster order before projecting to the decoder.
    - Decoder: `6`-layer (`d_model = 512, nhead = 8, d_ff = 2048`) causal
      Transformer over a compact `< 512`-token `Text Score 2` lexical
      vocabulary (where every category-exclusive construct maps to dedicated
      token IDs supporting exact `category_supervision_mask` logit masking).
3. **2-Class (`system`, `measure`) Page Detector (`D-FINE Small` & `RT-DETRv2`):**
    - Stride-`32`-aligned unpadded coordinate frame (source finding in
      `huggingface/transformers@v5.24.1` `image_processing_rt_detr.py#L295-L325`
      and `modeling_rt_detr_v2.py` `HybridEncoder`): unaligned widths/heights
      such as `739 x 1024` or `600 x 1024` produce mismatched `stride 16` (`47`
      or `38`) vs. `2x`-upsampled `stride 32` (`48` or `38 -> 76 vs 75`) feature
      maps in `HybridEncoder`, while `do_pad=True` shifts box normalization into
      the padded frame without `post_process_object_detection` undoing padding.
      W6 therefore computes per-page stride-`32`-aligned dimensions around long
      edge `L = 1024` (`L = 1280` comparison in Slice B): `scale = L /
max(W_orig, H_orig)`, `W_32 = max(32, round(W_orig * scale / 32) * 32)`,
      `H_32 = max(32, round(H_orig * scale / 32) * 32)` (e.g., `2300 x 3185` ->
      `736 x 1024`, divisible by `32` in both axes), and invokes
      `RTDetrImageProcessor` with **`size={"height": H_32, "width": W_32},
do_pad=False`** (`microbatch = 1` + gradient accumulation or same-`(W_32,
H_32)` buckets). Ground-truth `[cx, cy, w, h]` targets lie in `[0, 1]`
      over `(W_32, H_32)`. Because `DFineForObjectDetection`'s `distance2bbox`
      emits unclamped coordinates and stock `post_process_object_detection`
      invokes `torch.topk` internally before returning candidates, W6's
      evaluation postprocessor decodes directly from raw `outputs.logits`
      (`sigmoid`) and `outputs.pred_boxes` **independently per class** (`class
0` `system` ranked and truncated to `K_system = 32` per page; `class 1`
      `measure` ranked and truncated to `K_measure = 128` per page, so
      high-scoring `measure` boxes never displace `system` boxes — tested in
      Slice A), ranking queries within each class deterministically by `(-prob,
query_idx)` before top-K truncation (tested with tied logits at the
      cutoff), converting `cxcywh -> xyxy` scaled by `(W_orig, H_orig)`, and
      **clamping `[x0, y0, x1, y1]` to `[0, W_orig] x [0, H_orig]`** (discarding
      degenerate `x1 <= x0` or `y1 <= y0` boxes). **Unthresholded** valid top-K
      candidates per class feed `AP75` (`(-prob, page_id, query_idx)`), whereas
      the class operating threshold (`tau_system` / `tau_measure` selected on
      `synth_val` / inner folds) filters candidates strictly for operating-point
      recall/precision/ink-clipping metrics and crop extraction (exercised
      end-to-end through actual `DFineForObjectDetection` and
      `RtDetrV2ForObjectDetection` forward + raw post-processing on `2300 x
3185` and `600 x 1024` synthetic rasters in Slice A).
    - **Stock labeled training forward preserving denoising and auxiliary
      terms:** with `scipy` included in `w6-train-venv`, both
      `DFineForObjectDetection` and `RtDetrV2ForObjectDetection` invoke stock
      `model(pixel_values=..., labels=targets, return_dict=True)` directly so
      upstream label-conditioned denoising queries (`num_denoising = 100`),
      `RTDetrHungarianMatcher`, `D-FINE` fine-grained distribution focal loss
      and decoder distillation, and encoder/decoder auxiliary losses execute
      unmodified; Slice A labeled forward + `.backward()` CPU smoke tests (on a
      fixture with `>= 1` ground-truth box) explicitly assert that layer-indexed
      denoising keys (`loss_vfl_dn_0`, `loss_bbox_dn_0`, `loss_giou_dn_0`, plus
      `loss_fgl_dn_0` on `D-FINE`) are present and finite in `outputs.loss_dict`.
    - **Evaluation alignment across synthetic vs. real splits:** `measure`-box
      `AP75` and `IoU >= 0.85` are evaluated on **`synth_val` only**. On
      held-out `TRAIN_DEV` validation folds, `D-FINE` / `RT-DETRv2` and
      `comb_dp_blind` are compared side-by-side on 2D **`system`** boxes via:
      (i) pure box-geometry metrics (`IoU >= 0.85` recall/precision,
      ink-clipping count, merged-box count, split-box count, plus `AP75` on
      scored detectors; `comb_dp_blind` is unscored single-point), (ii) optional
      W5 two-staff predicate matching (`IoU >= 0.50` full-coverage +
      deterministic blind horizontal-projection staff comb inside each predicted
      box, reported separately from `comb_dp_blind`'s historical `318 / 323`),
      and (iii) downstream system-assembly pass rate.
4. **Constrained `Text Score 2` decoding (`decode_system_constrained`):**
    - Enforces **both** (a) an online **per-measure token cap** (`<= 192`
      cumulative generated tokens for a single logical measure — carrying the
      running token count across accepted split-measure fragments and resetting
      only when the measure closes, aborting that candidate immediately with
      `"length_cap"` if exceeded) **and** (b) a total system token cap
      (`<= 1,536` tokens).
    - Generates up to `K = 3` candidates (`beam = 3` ordered by log-probability)
      and accepts the first candidate that passes (i) `sheet_music_omr.parser`,
      (ii) `sheet_music_omr.semantics` (completed-measure durations), and (iii)
      `validate_system_prefix(prior_systems, candidate, expected_page_system=...,
is_final_system=...)`, which verifies the expected `(page, system)` tuple
      immediately on every system and invokes `sheet_music_omr.assembly` with an
      explicit **in-assembler `allow_open_prefix = not is_final_system` mode**
      (retaining `to = observed_end` on an unclosed trailing split measure
      instead of stripping `to`, running `assembly.py`'s existing step-6
      `_close_bracket` normalization across observed adjacent measure headers
      even when the trailing measure is unfinished, and deferring **only**
      checks whose outcomes depend on unseen future systems — terminal
      `relation_open` on still-open relations at the `to = observed_end`
      prefix boundary, `semantic/fragment` (`measures.py`) **solely on that
      last joined measure** when `observed_end < measure_length`, unresolved
      trailing `arc@rN:start` rewrites in `_Chains.arcs()`, and the unseen tail
      `[observed_end, measure_length)` — so `relations.py` open-tie timeline-endpoint checks (`observed_end`) and
      open-two-note-tremolo checks (no subsequent non-grace rhythmic event in
      the same `(staff, voice)` after the tremolo onset) work natively without
      synthetic rests while `assembly/measure_fill` gaps inside `[0,
observed_end)`, any non-final `semantic/fragment`, closed-measure
      `assembly/measure_fill` gaps, `split_len` mismatches, and post-
      `_close_bracket` `semantic/ending` volta errors are rejected immediately
      on the offending intermediate beam, and running strict unmodified
      `assemble()` when `is_final_system=True`; preserving `NEEDS_PERSON`
      review-marker status separately from validation errors, and tested in
      Slice A by asserting **both** intermediate prefix acceptance **and**
      strict final `assemble()` success on open `arc@rN:start`, an open tie
      ending at `observed_end` + an open two-note tremolo with a later note in
      another voice (and no subsequent non-grace rhythmic event in its own
      `(staff, voice)`) inside an unfinished split measure, and `ending=1:start`
      followed by an unbracketed unfinished measure, plus immediate
      intermediate rejection on open-slur + `split_len` mismatch, `[0,
observed_end)` gaps, `ending=2:single` -> `ending=end` volta beam
      fallback before system `3`, and final `assembly/measure_fill` fallback).
    - If all `K` candidates fail (or a prior system abstained), records `valid =
false` with explicit `abstention_reason` (`"parse_invalid"`,
      `"duration_invalid"`, `"assembly_prefix_invalid"`, `"length_cap"`, or
      `"upstream_carry_gap"`), never fabricating silent notation repairs.

## Pre-registered 4-fold TRAIN_DEV split, calibration, W7 sidecar and Slice B gates

1. **Pre-registered `4`-fold plate-group-disjoint `TRAIN_DEV` partition (source
   counts verified from `w2-s0-formal-3` `alignment/manifest.json` and
   `s0-environment-integrity-attestation.json`; `0` `TEST` pieces touched):**

    | Fold | Held-out `REAL_VAL` groups & cohorts                         | Held-out `TRAIN_DEV` batch IDs                | `REAL_VAL` pieces / pages / systems / measures | Remaining `REAL_TRAIN` pieces / systems / measures |
    | ---: | ------------------------------------------------------------ | --------------------------------------------- | ---------------------------------------------- | -------------------------------------------------- |
    |  `0` | `G5` (`book1`)                                               | `gold-07, gold-08, gold-09, gold-11, gold-12` | `5` / `17` / **`79`** / `339`                  | `11` / **`244`** / `1,262`                         |
    |  `1` | `G6` (all `5` eligible `TRAIN_DEV` pieces from `book2`[^b2]) | `gold-16, gold-17, gold-19, gold-20, gold-21` | `5` / `21` / **`82`** / `294`                  | `11` / **`241`** / `1,307`                         |
    |  `2` | `G1 + G2` (`book1`)                                          | `gold-10, gold-14, gold-15`                   | `3` / `17` / **`87`** / `487`                  | `13` / **`236`** / `1,114`                         |
    |  `3` | `G4` (`book1`) + `G7` (all `2` pieces of `g7`)               | `gold-13, gold-22, gold-23`                   | `3` / `14` / **`75`** / `481`                  | `13` / **`248`** / `1,120`                         |

    [^b2]:
        `gold-18` belongs to `book2` and remains permanently sealed in frozen
        `TEST` (`w2-s0-formal-3`).

    **Invariants:** every plate group (`G1, G2, G4, G5, G6, G7`) stays `100%`
    intact inside a single validation fold, and every `REAL_TRAIN` complement
    holds **`236`–`248` systems** (`3.9x`–`4.1x` above the `60`-system
    real-replay threshold).

2. **Leak-free out-of-fold confidence calibration and W7/W8 schema alignment:**
    - **Synthetic-only vs. replay calibration cross-fitting:**
        - For **synthetic-only** checkpoints (which never train on `TRAIN_DEV`),
          reporting calibration metrics (`AUROC`, `AURC`, `ECE`) or `20%` flag
          decisions on held-out fold `f` (`REAL_VAL_f`) fits temperature or
          Platt scaling strictly on the other `3` folds (`{0, 1, 2, 3} \ {f}`).
        - For **Slice B `TRAIN_DEV` replay** runs (where an outer fold-`f` model
          trains on `{0, 1, 2, 3} \ {f}`), calibrating outer fold `f` fits the
          calibrator on inner validation predictions from **two-fold-held-out**
          replay runs trained strictly on `{0, 1, 2, 3} \ {f, g}` (`g != f`,
          retaining `>= 154` real training systems per inner run, `> 2.5x` the
          `60`-system threshold) so `REAL_VAL_f` never leaks through either
          recognizer weights or calibrator fitting (retaining the explicit
          `conditional on upstream synthetic finalist selection` label).
          Categories with `< 10` positive/error instances in the fitting folds
          report `"insufficient_support"`. Before Slice B's single frozen `TEST`
          pass, one frozen production calibrator is refit across out-of-fold
          `TRAIN_DEV` predictions.
    - **Prediction-side W7 sidecar (`omr-w7-sidecar-v1`) vs. aligned real-data
      `omr-discrepancy-log-v1`:**
        - `omr-w7-sidecar-v1` is emitted for any recognizer prediction run
          (`synth_val`, `TRAIN_DEV`, or Slice B `TEST`), keyed by prediction
          `(run_id, sample_or_piece_id, page_index, system_index,
pred_measure_ordinal, staff)` where `pred_measure_ordinal` (`int |
null`) and `staff` (`int | null`) are `1`-based on parsed system
          measures and **`null` on a single system-level abstention sentinel
          row** emitted whenever a system abstains (carrying
          `text_score_v2_slice = null`, `abstention_reason != null`,
          `page_system_bbox_px`, `raw_logprob`, `calibrated_confidence = 0.0`,
          **`mandatory_abstention_review = true`**, **`flagged_at_20pct =
null`** — tracked and reported as mandatory abstention review overhead
          separately from the `<= 20%` calibrated draft-measure disagreement
          budget — and `aligned_gold_measure_ordinal = null`, tested in Slice A
          when all `K` beams fail). Parsed rows populate `text_score_v2_slice`,
          `page_system_bbox_px`, `page_measure_bbox_px` (`null` when
          unpredicted), `carry_out_text`, `raw_logprob`,
          `calibrated_confidence`, `category_confidences`, `symbol_posteriors`
          (`list[dict] | null`), `coverage_mask` (`dict[str, bool]`),
          `mandatory_abstention_review = false`, `flagged_at_20pct` (`bool |
null`: `null` on `synth_val` or unaligned prediction measures where no
          draft-measure flag budget applies, and populated directly from the
          original budgeted `(gold_id, draft_measure_ordinal)` flag set via
          prediction-to-draft measure alignment rather than OR-aggregated
          gold-aligned discrepancy rows — while unpredicted draft measures are
          still budgeted in `omr-discrepancy-log-v1` which remains unchanged),
          `abstention_reason` (`null`), and `aligned_gold_measure_ordinal`
          (`int | null`).
        - `omr-discrepancy-log-v1` (`evaluation-protocol.md`) remains **strictly
          unchanged** and is emitted **only** on eligible aligned real-data
          evaluations (`TRAIN_DEV` or Slice B `TEST` on `gold-01`–`gold-23`),
          never on `synth_val`.
3. **Pre-registered Slice B selection, conditional replay and `TEST` rules:**
    - Pooled `4`-fold `TRAIN_DEV` scores used to choose the synthetic-only
      finalist across Arm A and Arm B are reported explicitly as **cross-validated
      model-selection evidence** (conditional on selection across `TRAIN_DEV`),
      not unbiased post-selection test estimates.
    - From the selected synthetic-only checkpoint, Slice B runs matched-step
      local branches per `TRAIN_DEV` fold (`synthetic continuation` vs.
      `REAL_TRAIN + synth_train replay` with `open_reading_masks` loss masking)
      evaluated on each fold's held-out `REAL_VAL_f` (`0` `TEST` touches;
      reported as conditional on the upstream synthetic-architecture choice).
    - Only **one** final pre-registered `"W6-pilot-final"` evaluation touches
      frozen `TEST` in Slice B (logged in `DOWNLOADS/w2-touch-log.jsonl` within
      W2's `3`-touch pilot ceiling).

## Offline per-system copista-28m TRAIN_DEV baseline protocol

1. **Portable `TRAIN_DEV`-only starting-state verification and zero-file
   pre-reservation (`0` `TEST` touches):**
    - **Threat boundary and portable starting state
      (`docs/engineering/engineering-principles.md#security`):** runs execute on
      a single-operator local workstation where `--traindev-root` is a dedicated
      symlink-free, worktree-disjoint `TRAIN_DEV`-only directory supplied by the
      repository owner / local operator (any new preparation of private
      `TRAIN_DEV` artifacts requires an accepted
      [Delivery Wave](../../../../../docs/delivery-wave.md) entry now that the
      `#1766`/`#1769` W6 Slice A grant is retired, and no Slice A or Slice B
      runner scans or copies from mixed `23`-piece directories).
      `--traindev-root` holds
      strictly the `102` `TRAIN_DEV` leaves across `gold-07`–`gold-17` and
      `gold-19`–`gold-23` (`pages/gold-{07..17,19..23}-p<NN>.png`,
      `gold/gold-{07..17,19..23}/accepted.musicxml`, normalized Stage S0 initial
      drafts at `gold/gold-{07..17,19..23}/draft.musicxml` sourced from
      `build-01/score.musicxml` on `15` pieces and `draft.musicxml` on
      `gold-07`, and `traindev-manifest.json` carrying `TRAIN_DEV`-only approved
      system boxes, measure ranges, `converged_aspects` and
      `open_reading_masks`), whose canonical `(gold_id, relpath,
expected_sha256)` inventory (`omr-w6-traindev-portable-v1`) matches
      `asset_locks.py`'s single committed `EXPECTED_TRAINDEV_PORTABLE_SHA256`
      digest ([OMR-REQ-015](requirements.md#omr-req-015-privacy-and-fixture-provenance):
      zero individual private hashes, paths or boxes committed in git;
      legacy `staging-attestation.json` or `traindev-root-anchor` records
      written during Slice A remain tolerated without host `(st_dev, st_ino)` or
      `0o500`/`0o400` permission sealing so `--traindev-root` relocates portably
      across hosts).
    - **Historical Slice A zero-file pre-start reservation:** during the
      completed Slice A `run-copista-per-system` baseline (now retired on `main`,
      with `DOWNLOADS/w6-slice-a-run-ledger.jsonl` preserved read-only and active
      execution routed to W6 GPU Slice B), **before opening `--traindev-root` or
      any private file**, the runner checked git clean-tree state (on `--formal`),
      acquired `.w6-slice-a-run-ledger.lock`, verified preserved prior campaign
      ledgers, and wrote `1` pre-start invocation reservation (retained on any
      subsequent failure or abort; production Slice A CLI writes now fail closed
      as retired while offline fixture tests exercise the reservation contract).
    - **Pre-read relpath confinement and `SHA-256` verification:** strictly
      **after** reservation, `open_verified_traindev_root` verifies
      `--traindev-root` is symlink-free and outside every git worktree, checks
      the directory's exact `102`-relpath `TRAIN_DEV` allowlist and
      `traindev-manifest.json`'s `16`-piece header before reading any page or
      MusicXML payload, and verifies all `102` leaf `SHA-256` digests against
      `EXPECTED_TRAINDEV_PORTABLE_SHA256`.
2. **Single persistent `unshare -rn` batch worker (`1` CLI run = `1`
   `unshare -rn` worker = `1` ledger slot):**
    - Extracts blind `comb_dp_blind` `2`-staff system crop PNGs across the `69`
      verified `TRAIN_DEV` page PNGs (`0` manual `box-overrides.json` boxes),
      freezes those blind crop coordinates before consulting W3 oracle boxes,
      and spawns **one** `unshare -rn` persistent `DOWNLOADS/w2-copista-venv`
      (`copisteria@2be4a9d8`, `copista-28m@44464d1`) inference worker in its own
      process group (`start_new_session=True`, `close_fds=True`).
    - The parent monitors a monotonic `300`-second per-page pipe heartbeat: if
      the worker stalls past `300` seconds on any page, the parent terminates
      the worker process group (`os.killpg(..., SIGKILL)`), records status
      `124`, marks stalled/remaining pages fail-closed, cleans the scratch
      directory after process exit, and **settles the `1` charged invocation
      without spawning any replacement worker**.
3. **Oracle-system-partitioned alignment, spurious-crop penalty and fail-closed
   scoring:**
    - Concatenates surviving per-crop MusicXMLs per piece with `(page_index,
system_index)` `<print>` boundaries and isolated spanner numbers without
      fabricating missing bars, and freezes blind second-reader flags from blind
      predictions before oracle matching.
    - Matches the frozen blind `comb_dp_blind` crops `1:1` against W3's
      `TRAIN_DEV` oracle system boxes under W5's matcher (`IoU >= 0.50`
      full-coverage `2`-staff predicate): (a) candidate measures from a `1:1`-
      matched crop align **strictly within that matched oracle system's
      reference measure interval `[m_start, m_end]`** (never crossing into an
      adjacent or post-gap system's measures even on identical repeated bars),
      (b) any parsed blind crop **without** a `1:1` oracle match (spurious crop
      or losing split/merge fragment) receives an empty allowed reference
      interval (`allowed_ref_ordinals = ∅`) so all of its emitted measures
      remain unmatched and incur W2's unchanged extra-measure penalty (covered
      by a Slice A regression test with a spurious crop repeating a neighboring
      bar alongside a missing-middle-system test), and (c) every measure of any
      missed, merged, split or unparsed oracle system scores fail-closed
      (`A`-error = `1.0`).

## Finite execution bounds, ledgers, stops, privacy and cleanup

- **Persistent non-resettable Slice A safeguards (historical Slice A campaign
  completed and retired on `main`; implemented in
  `sheet_music_omr.training.ledgers` as self-contained files inside `DOWNLOADS/`
  that Slice B imports and verifies read-only by `SHA-256` without hidden
  `~/.local/state` anchors, while active GPU provisioning, training, and
  evaluation route to W6 Slice B under
  [`docs/delivery-wave.md`](../../../../../docs/delivery-wave.md)):**
    1. **Download ledger (`DOWNLOADS/w6-slice-a-download-ledger.json`, settled at
       `443,814,298 / 15,000,000,000` bytes and now read-only in production):**
       under an exclusive lock, reserved artifact byte budgets against
       `asset_locks.py` before fetching any `w6-train-venv` wheel or
       `w6-model-meta` file (retaining failed or crashed reservations
       conservatively, reusing verified cached files at `0` new bytes, and
       failing closed on any remote `.py` file or checkpoint weight file),
       stopping before cumulative Slice A downloads exceeded **`15,000,000,000`
       bytes (`15 GB`)**.
    2. **Generated disk cap:** all local Slice A dataset and run directories
       reside under `RUNS/w6-slice-a-*` (`56,639,196,692 / 100,000,000,000`
       bytes settled on Slice A retirement; no further Slice A campaign runs are
       authorized, while fixture/test packaging retains per-worker Verovio and
       sink headroom checks against `100,000,000,000` bytes).
    3. **Per-run and per-worker bounds:** at most **`15,000` reserved or
       rendered pages** in any single rendering run and **`300` seconds** per
       renderer batch worker or per-page `copista` deadline.
    4. **Persistent run ledger (`DOWNLOADS/w6-slice-a-run-ledger.jsonl`, settled
       at `18,150` charged pages and `3 / 10` `copista-28m` starts and now
       read-only in production):** under an exclusive lock
       (`.w6-slice-a-run-ledger.lock`), wrote an atomic pre-start reservation
       **before** starting (i) **any** non-exempt staged-corpus synthetic
       rendering run (`>= 1` planned page, regardless of page count, `--formal`
       flag or outcome, charging full `reserved_pages` on unsettled crashes and
       `max(actual_pages, 1)` on aborted starts) or (ii) **every** private-input
       `copista-28m` per-system invocation (`1:1` single-worker architecture,
       regardless of purpose — benchmark, debugging or smoke — page count,
       `--formal` flag or outcome), stopping fail-closed before exceeding:
        - **`35,000` cumulative reserved/settled rendered pages** across all
          non-exempt Slice A rendering runs;
        - **`10` cumulative private-input `copista-28m` per-system
          invocations**; or
        - **`0` `TEST` touches** (enforced via the verified `16`-piece
          `TRAIN_DEV` allowlist and `TEST` digest exclusion check).
          Only repository-fixture and synthetic-fixture CPU unit/scenario/smoke
          tests with zero network fetches, zero staged-corpus batch rendering
          and zero private-input access remain exempt.
- **Stop conditions and cleanup:** process-group termination and scratch cleanup
  on worker exit or timeout, clean-tree and per-run renderer/asset digest
  attestation on `--formal` runs (accepting any `MuseScore 4.x` release via
  cached `.mpos / 12.0 <= 2.0 px` calibration and recording `(version,
executable_sha256)` provenance at start/end without binary-hash allowlists),
  drifted-pin blocking under the mutable-source recheck gate, and two-tier
  [OMR-REQ-015](requirements.md#omr-req-015-privacy-and-fixture-provenance)
  privacy enforcement: `run-copista-per-system` remains confined strictly to
  `--traindev-root` (`16` `TRAIN_DEV` pieces) and runs path-pattern scrubbing on
  its local outputs, while a separate standalone read-only publication gate
  (`scan-public-report`, permitted under the Wave's local private-archive
  inspection grant to read `formal-5/gold/mapping.json`'s `23`-identity token
  list while receiving **only** the candidate aggregate Markdown/JSON report
  text and zero `TEST` score XMLs or rasters) verifies `privacy.scan` across all
  `23` private gold identities before any public summary is written or posted.

## W6 GPU Slice B execution, replay, pre-registration and single-pass TEST protocol

Under the retired W6 GPU Slice B grant
([PR #1906](https://github.com/hcoona/three/pull/1906), accepted on completion in
[#1498 comment 7252156153](https://github.com/hcoona/three/issues/1498#issuecomment-7252156153))
and [OMR-REQ-031](requirements.md#omr-req-031-slice-b-gpu-training-replay-and-single-test-pass),
`sheet_music_omr.training` (`slice_b_ledgers.py`, `slice_b_worker.py`,
`slice_b_runner.py`, and `cli.py`) executes strictly locally inside WSL2 on the
RTX 4090 (`24 GB`) host in the following gated order:

1. **Ordered `TRAIN_DEV`-only phases (`0` `TEST` touches):**
    - **`E0` zero-shot baselines (`eval-w6-traindev --mode e0`):** runs offline
      `unshare -rn` inference (`300`-second per-page heartbeat timeout) across
      `Qwen/Qwen3-VL-2B-Instruct@89644892e4`, `Qwen/Qwen3.5-2B@15852e8c16`, and
      `PaddlePaddle/PaddleOCR-VL-1.6@132c45f52c` on blind `14.0 px`-resampled
      `comb_dp_blind` crops from the `69` `TRAIN_DEV` pages (`323` oracle
      systems) using a deterministic non-private `Text Score 2` syntax header
      guide (stripping optional outer Markdown code fences before strict
      `decode_piece_systems_blind` validation), scoring alongside Slice A's
      completed `copista-28m@44464d1` per-system baseline.
    - **Synthetic GPU training (`train-w6-gpu`):** runs offline `bf16` CUDA
      training (`28,800`-second = `8`-hour per-run timeout, streaming VLM
      weights onto GPU with `low_cpu_mem_usage=True` and dropping sequential PNG
      page cache via `POSIX_FADV_DONTNEED` to keep WSL2 host RAM bounded) across
      Arm A (`bf16` LoRA `r=32, alpha=64` on `w6-crops-20k`, scaling the top
      candidate to `w6-crops-50k` and optionally testing
      `Qwen/Qwen3-VL-4B-Instruct@ebb281ec70`), Arm B (`convnext_tiny` `stride
16` vs. `stride 8 + 16` and `MonkeyOCRv2-S` on `w6-crops-50k`), and the
      2-class (`system`, `measure`) page detectors
      (`ustc-community/dfine-small-coco` at `L = 1024` vs. `1280` and
      `PekingU/rtdetr_v2_r18vd` on `w6-crops-50k` `page-boxes.jsonl`,
      selecting `tau_system` and `tau_measure` on `synth_val`).
    - **`4`-fold `TRAIN_DEV` evaluation and selection (`eval-w6-traindev --mode
detector-cv | synthetic-cv`):** compares trained 2-class page detectors
      side-by-side against `comb_dp_blind` across `TRAINDEV_FOLDS_4` (pure 2D
      geometry `AP75` / `IoU >= 0.85` / ink-clipping / merged / split counts vs.
      optional W5 two-staff predicate), evaluates synthetic-only recognizer
      candidates on blind `14.0 px`-resampled crops across `TRAINDEV_FOLDS_4`
      (`evidence_role = "cross_validated_selection"`), fits leak-free
      `{0, 1, 2, 3} \ {f}` out-of-fold `platt` and `temperature` calibrators,
      and emits schema-validated `omr-w7-sidecar-v1` and
      `omr-discrepancy-log-v1`.
    - **Matched-step `TRAIN_DEV` replay and pre-registration (`run-w6-replay`):**
      from the selected synthetic-only recognizer checkpoint, reserves and
      settles each worker start individually in `w6-slice-b-run-ledger.jsonl`
      (checking `slice_b_disk_bytes < 150 GB` and start caps before every worker
      start), trains matched-step `synthetic_continuation` vs.
      `real_plus_synth_replay` (`1:1` interleaved `REAL_TRAIN` oracle `14.0 px`
      crops + `synth_train` replay with `open_reading_masks` measure tokens
      masked to `-100`) across all `4` folds plus the `6` unique
      two-fold-held-out `{0, 1, 2, 3} \ {f, g}` inner replay models (`>= 154`
      real systems each) feeding `_score_recognizer_on_traindev(...,
replay_inner_predictions=...)` so calibration metrics, sidecar, and
      discrepancy log all use leak-free two-fold-held-out calibrators; if
      replay improves over synthetic continuation, trains `1` full-`TRAIN_DEV`
      production replay checkpoint traversing all `323` `TRAIN_DEV` systems
      (`16` pieces) + `synth_train` replay, refits the single frozen
      out-of-fold production Platt calibrator on `TRAIN_DEV`, writes the
      immutable `"W6-pilot-final"` freeze manifest
      (`omr-w6-pilot-final-preregistration-v1`, binding `SHA-256` digests of
      the selected recognizer checkpoint, optional detector checkpoint, and
      production calibrator alongside the `3` completed `E0` VLM run IDs,
      `synthetic_selection_run_id`, `replay_ablation_run_id`, and `0` prior
      `TEST` touches), and anchors `preregistration_sha256` write-once in
      `w6-slice-b-run-ledger.jsonl`.
2. **Single-pass `"W6-pilot-final"` frozen-`TEST` evaluation (`run-w6-pilot-final`):**
    - Requires a clean git tree, WSL2 + `RTX 4090` CUDA runtime verification,
      a `SHA-256`-verified `omr-w6-pilot-final-preregistration-v1` manifest
      matching the write-once ledger anchor and whose prerequisite `E0` (`3`
      models), synthetic-selection, and `29+` replay-ablation subruns are all
      settled `completed` in `w6-slice-b-run-ledger.jsonl` (permitting zero
      `--no-formal`, model, detector, beam or threshold overrides), and
      preflight verification of `w2-s0-formal-3` (including `s0-public.json`
      `TEST` `second_reader`), `immich-20261031`, `desk-study` T01 reports, and
      `req012-private-manifest.json` **before** acquiring locks or opening any
      `TEST` file.
    - Under exclusive locks on `.w6-slice-b-disk.lock`,
      `.w6-slice-b-run-ledger.lock` and `.ledger.lock`, verifies `0` prior
      `pilot_final_test` entries and `6` preserved lines in
      `DOWNLOADS/w2-touch-log.jsonl`, then writes and `fsync`s **both** the
      `started` reservation in `DOWNLOADS/w6-slice-b-run-ledger.jsonl` **and**
      line `7` in `DOWNLOADS/w2-touch-log.jsonl` (`purpose: "W6-pilot-final"`,
      `1 / 3` cumulative pilot touches; aborting before opening `TEST` if either
      write fails).
    - Runs offline `unshare -rn` blind detection and constrained decoding
      (`300`-second per-page heartbeat across all `expected_pages`, including
      any zero-crop page) across the `7` frozen `TEST` pieces (`23` pages,
      `111` systems, `432` measures), applies the frozen `TRAIN_DEV` production
      calibrator to blind prediction measure confidences before ranking `20%`
      blind second-reader flags, scores drafter and second-reader comparisons
      against Stage S0 `agent-build-01` and `copista-28m@44464d1` (including
      `s0-public.json` `TEST` `second_reader` side-by-side), validates
      `omr-w7-sidecar-v1` + `omr-discrepancy-log-v1` + post-run private-XML
      `SHA-256` immutability + `OMR-REQ-015` `privacy.scan`, and settles
      `w6-slice-b-run-ledger.jsonl`.
3. **Persistent Slice B ledgers and soft local caps:**
    - `DOWNLOADS/w6-slice-b-download-ledger.json`: `60,000,000,000`-byte (`60
GB`) artifact-payload ceiling, reserving `expected_bytes` before transfer
      and charging partial or failed payload reads.
    - `DOWNLOADS/w6-slice-b-run-ledger.jsonl`: `<= 40` `train_gpu` starts (`8`h
      timeout), `<= 30` `eval_traindev` starts (`300`s/page timeout), `<= 1`
      `pilot_final_test` pass, and serialized soft local caps of
      `150,000,000,000` bytes (`150 GB`) across `RUNS/w6-slice-b-*` and `5,000`
      optional diagnostic synthetic pages (`<= 200` validated canonical
      measures/job, charging `max(actual_pages, 1)`), checked before each
      dispatch and settled serially before the next campaign run starts. All W1
      through W6 Slice A and Slice B ledgers and `w2-touch-log.jsonl` are
      retained permanently without reset or deletion.

## W7 carry-decoupled segment decoding, second-reader alignment and TRAIN_DEV protocol

Under the retired W7 carry-decoupled `TRAIN_DEV` Delivery Wave grant
([PR #2047](https://github.com/hcoona/three/pull/2047), amended in
[PR #2056](https://github.com/hcoona/three/pull/2056)) and
[OMR-REQ-032](requirements.md#omr-req-032-segment-decoding-whole-edition-rebinding-and-lease-recovery),
`sheet_music_omr` evaluated carry-decoupled blind segment decoding and
page/system-anchored second-reader draft alignment strictly on `TRAIN_DEV` (`0`
`TEST` touches, `0` downloads, `0` GPU training):

1. **Subject, confinement and reproducible starting state:**
    - Enforce `check_outside_repository` on disjoint `DOWNLOADS` and
      `RUNS/w7-*` roots, reject symlinks under `RUNS/w7-*`, and access private
      `TRAIN_DEV` inputs **exclusively** through `open_verified_traindev_root`
      (`102`-leaf `EXPECTED_TRAINDEV_PORTABLE_SHA256` allowlist covering the
      `16` `TRAIN_DEV` pieces, `69` pages, `323` oracle systems, and `1,601`
      measures — never opening mixed `23`-piece directories).
    - Verify read-only by full `SHA-256` all `9` settled W1–W6 campaign ledgers
      (`PRIOR_CAMPAIGN_LEDGER_SHA256S` in `training/ledgers.py` for the `5`
      W1–W5 ledgers, `7`-line `w2-touch-log.jsonl`
      `f62dbb305e66598fc38bd01568af28d7e164703e227c0dc5c386bd3216bfacbf` at
      `1 / 3` pilot touches, `w6-slice-a-download-ledger.json`
      `9a4c84f60f73155a4f5169f367e8a5ebca51cf5c0c2ab0758c6c7b37a6331711`,
      `w6-slice-a-run-ledger.jsonl`
      `e2120f815812a8ac181fc671cef40af1446f2cc27688aa0244282d2c70dc9004`,
      `w6-slice-b-download-ledger.json`
      `2e5d03f6fe08a62f201a8f2c5d67f9791ea07186f2d7b1c912c636d485b6931d`, and
      `w6-slice-b-run-ledger.jsonl`
      `c63692c184cb6b2286b991ade9caab12ab0294162a978e9c9d2619e463274945`), the
      locked WSL2 RTX 4090 (`24 GiB`) `w6-gpu-venv` (`CUDA 13.2` wheel lock
      `758a63819881aa687e9e6e969f454055f5c4559458d87a6d4b98502d757e273e`,
      metadata lock
      `4ae3c88d9040430d4d9558ba923916bfc2f259b5ea213eadf2d453f406c4972d`, base
      weight lock
      `f2a251b6f035fc12f3d6a18ab0fd04cb7a0fca796908f597df26cda6dfca6669`,
      `trust_remote_code=False`), and the two frozen `50k` checkpoints:
      `w6-slice-b-arma-top2b-50k/checkpoints/best` (`Qwen/Qwen3.5-2B` LoRA:
      `adapter_model.safetensors`
      `44a2b28acfc6f8a3fbb8c24a60a643a65a68fe471e2d53e9d00cbe6f2fa8917f`,
      `adapter_config.json`
      `af983320d5f0425dbe938dff464b2a071ba2887e4ee092359431ebde9eb3cdb9`) and
      `w6-slice-b-armb-top-50k/checkpoints/best` (`zenosai/MonkeyOCRv2-S`:
      `model.safetensors`
      `176c872b3b84ba4831a3ed55223b5932511ea01ad10d136911adde5caf1ceed1`,
      `arm_b_config.json`
      `820185f724091e91e1b7a31505ffc5cfdc6552f8a4b36f1f2dd2cbead1d90d4f`).
      Published `w6-slice-a-copista-formal-2`
      (`copista-per-system-traindev.json`
      `fb804747aebc0e591fa04672e9f6361f6d06578834cb843e43c1795912a1ea74`) and
      Stage S0 (`s0-public.json`
      `371e0a851dbfd64ef2ec95a3d91b5afaa22044d3bf7a455134b991970206a6a9`) serve
      as read-only aggregate comparison summaries (`0` Copista reruns).
2. **Decoding, blind flag-freeze order and contract obligations:**
    - **Pure-blind segment-resumed decoding (`resume_after_gap=True`):** when a
      system fails constrained validation, `decode_piece_systems_blind` records
      the direct `abstention_reason` on that system only, resets the local
      segment accumulator, and prompts the next crop as a fresh blind segment
      root (first using a clean barline-reset prompt seeded only from the last
      accepted model system's `(key, meter, clefs)` header when available, with
      standalone header-discovery fallback reading clefs/key/meter directly from
      the crop if rejected or when `(1, 1)` failed), consulting zero `draft` or
      gold inputs (`P0` blindness). Surviving segments convert to MusicXML via
      standalone segment normalization and `concat_system_predictions` while
      preserving `failed_crops` so whole-piece `Complete` delivery remains
      blocked (`needs-person`) whenever any system abstains (distinct from
      paper-to-reading `NoSilentLoss`, which is evaluated post-freeze against
      oracle `Y_gold`).
    - **Blind-only window alignment & `FreezeFlags` before `Reveal`:** page and
      system measure windows for `P0 <-> D` alignment are derived **strictly
      from blind inputs** (`comb_dp_blind` `(page_index, page_system_index)`
      crop coordinates on `P0` and `<print>` page/system tags or proportional
      `1..M_draft` measure-index scaling on `draft.musicxml` `D` alone — zero
      oracle `traindev-manifest.json` or `accepted.musicxml` consultation).
      Optional `<= 10%` and `<= 20%` (`floor(M_draft / 5)`) draft-measure flags
      are computed and frozen from `(P0, D, out_of_fold_calibrator)` **before**
      revealing `accepted.musicxml`, oracle system boxes, or
      `open_reading_masks`, reporting mandatory system abstentions separately
      alongside single-reader (`Qwen/Qwen3.5-2B 50k`, `MonkeyOCRv2-S 50k`) and
      two-architecture multi-reader (`Qwen/Qwen3.5-2B 50k` +
      `MonkeyOCRv2-S 50k` within the same `<= 20%` budget) `TRAIN_DEV`
      development/ablation recalls.
    - **`#1986` & `#2004` contracts:** enforces immutable `P0` (`FirstReading`)
      vs. whole-score rebound `WorkingEdition` (`rebind_score_edition`), makes
      `w2-touch-log.jsonl` the sole authoritative `TEST`-touch lease write
      (`Pilot.Issue`, carrying inline `OMR-REQ-019` fields before any future
      `TEST` read or run-fence entry while keeping lines `1..7` bit-identical)
      paired with `reconcile_run_ledger` (`Pilot.Recover` settling orphaned
      run-fence `"started"` entries as `"aborted"` after verified lock/worker
      stoppage with zero refunds), and uses `training_voices=True` on
      training-only `REAL_TRAIN` slice extraction.
3. **Bounds, hard disk allowance, stop conditions and privacy:**
    - **Every** `run-w7-traindev` invocation that accesses `--traindev-root`
      (including smoke/debug, failed, or aborted starts; only synthetic-fixture
      tests that never open `--traindev-root` are exempt) acquires
      `.w7-traindev-disk.lock` and `.w7-traindev-run-ledger.lock`, reserves a
      per-run write allowance of `1,000,000,000` bytes (`1 GB`) by verifying
      `w7_disk_bytes(RUNS) + 1,000,000,000 <= 20,000,000,000` (`20 GB` hard
      ceiling) and no unsettled `"started"` entry (unless reconciled via
      `Pilot.Recover` after verified stoppage), enforces that `1 GB` per-run
      write budget across all `scratch/` and retained output writes during the
      run, and `fsync`s `started` in `DOWNLOADS/w7-traindev-run-ledger.jsonl`
      within **`<= 15` total starts** before opening `--traindev-root`.
    - Workers execute offline inside `unshare -rn` (`HF_HUB_OFFLINE=1`,
      `TRANSFORMERS_OFFLINE=1`) under a `300 s`/system-crop heartbeat supervisor
      that kills the worker process group on timeout; `finally:` deletes
      `scratch/` and `fsync`s `settled` (`completed` / `failed` / `aborted`)
      with zero start refunds.
    - Stops immediately (exit `2`) on dirty git tree (when `--formal` is set),
      ledger/checkpoint/`traindev-root` `SHA-256` drift, any `TEST` or
      `w2-touch-log.jsonl` write attempt, worker timeout, or budget exhaustion.
      Raw diagnostics remain local; local outputs scrub paths, and only
      sanitized aggregate Markdown/JSON reports are passed to standalone
      `scan-public-report` (`OMR-REQ-015`). Prior W1–W6 ledgers follow
      [W6 Slice B ledger retention](#w6-gpu-slice-b-execution-replay-pre-registration-and-single-pass-test-protocol),
      settled `w7-traindev-run-ledger.jsonl` (`8` lines, `4 / 15` starts,
      `SHA-256`
      `1dc0788a5bee219aca246110a94833806de6ffa92f7800e2084e850ce7748f36`) is
      retained permanently without reset or deletion, and `RUNS/w7-*` run
      directories (`4,292,793` retained bytes across `RUNS/w7-*`) are retained
      without reset or deletion unless explicitly deleted by the repository
      owner after closure.

## W8 CUDA flywheel, learning curve, silver gating and GRPO protocol

Under the retired W8 GPU Delivery Wave grant
([PR #2139](https://github.com/hcoona/three/pull/2139), amended in `#2243` and
`#2249`; retired on completion with results in
[#1500 comment 7421824699](https://github.com/hcoona/three/issues/1500#issuecomment-7421824699)
and receipt
[`7421832483`](https://github.com/hcoona/three/issues/1500#issuecomment-7421832483))
and
[OMR-REQ-033](requirements.md#omr-req-033-w8-cuda-flywheel-silver-gating-grpo-and-single-test-pass),
`sheet_music_omr` executed the local GPU-dependent W8 (`#1500`) and W7
(`#1499`) experiments on the owner's WSL2 RTX 4090 (`24 GiB`, `local_gpu_only`)
workstation:

1. **Subject, preserved W1–W7 state and isolated `w8-gpu-venv` provisioning:**
    - Verify read-only by full `SHA-256` all `10` settled W1–W7 ledgers: the `9`
      W1–W6 ledgers listed in the W7 protocol above (`w2-touch-log.jsonl` lines
      `1..7` `f62dbb305e66598fc38bd01568af28d7e164703e227c0dc5c386bd3216bfacbf`
      preserved bit-identical at `1 / 3` pilot touches) plus settled
      `w7-traindev-run-ledger.jsonl`
      (`1dc0788a5bee219aca246110a94833806de6ffa92f7800e2084e850ce7748f36`),
      alongside `w6-crops-50k/summary.json` (`b0f3cf6e...`), the `102`-leaf
      `EXPECTED_TRAINDEV_PORTABLE_SHA256` (`d52fbea0...`), and the frozen W6
      `50k` checkpoints (`44a2b28a...` / `176c872b...`), keeping
      `DOWNLOADS/w6-gpu-venv` untouched.
    - `setup-w8-gpu-venv` requires `W8_EXTRA_GPU_WHEELS` and
      `W8_CAUSAL_CONV1D_SDIST_LOCK` admitted in `training/asset_locks.py` on
      `main` before transfer, and reserves exact artifact byte sizes before
      HTTPS transfer in append-only `DOWNLOADS/w8-download-ledger.json` within a
      `5,000,000,000`-byte (`5 GB`) ceiling (`0` new bytes for cached
      `w6-wheels`, charging partial/failed transfers):
      `einops-0.8.2-py3-none-any.whl` (`MIT`, `65,638` B,
      `54058201ac7087911181bfec4af6091bb59380360f069276601256a76af08193`),
      `fla_core-0.6.0-py3-none-any.whl` (`MIT`, `1,085,221` B,
      `b0708b70e0b119cd58a0a5146ea56cb175cef6ed969d8ac60267e3e077ce3ebd`),
      `flash_linear_attention-0.6.0-py3-none-any.whl` (`MIT`, `403,549` B,
      `6dec9735f8454523c13553622e98aff30152dde6586b4ac7d88010fbb7a06b5f`),
      `ninja-1.13.2-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl`
      (`Apache-2.0`, `183,365` B,
      `65a24341b5ac09fcadcc37082660be40a94174e51a937fabf6e2cae26225fa2c`),
      `wheel-0.46.3-py3-none-any.whl` (`MIT`, `30,557` B,
      `4b399d56c9d9338230118d705d9737a2a468ccca63d5e813e2a4fc7815d8bc4d`), and
      `causal_conv1d-1.7.0.tar.gz` (`BSD-3-Clause`, `30,328` B,
      `3202758494eaa7b597ce1c282dfa188889506bfcb92cad3c407d26736bfcd32b`).
    - Builds `causal-conv1d` **offline** inside `unshare -rn` (`--no-index
--no-build-isolation --no-deps`, `CAUSAL_CONV1D_FORCE_BUILD=TRUE`,
      `CUDA_HOME=/usr/local/cuda-13.2`, `TORCH_CUDA_ARCH_LIST=8.9`), records the
      resulting `cp314` wheel's byte size, `SHA-256`, and `nvcc` version in
      `DOWNLOADS/w8-built-wheels/build-manifest.json`, installs the locked wheel
      set `--no-index --no-deps` into `DOWNLOADS/w8-gpu-venv`, and runs both:
      (i) a live CUDA prefill + cached single-token decode check on `Qwen3.5`
      that instruments `fla.ops.gated_delta_rule.chunk_gated_delta_rule`,
      `fla.ops.gated_delta_rule.fused_recurrent_gated_delta_rule`,
      `causal_conv1d.causal_conv1d_fn`, and
      `causal_conv1d.causal_conv1d_update` to positively assert **`call_count >
0` on CUDA tensors for all four entrypoints** plus zero fallback warnings,
      and (ii) a deterministic `token-cap-audit.json` pass over
      `w6-crops-50k/synth_val/crops.jsonl` (`SHA-256` `755e9446...`) that
      replays **both** the online generation `_MeasureBudget` (`advance` +
      `can_end` EOS termination) **and** candidate-validation `_TokenBudget`
      (`feed` + `finish`, propagating split-measure `carry_measure_tokens`
      seeds across systems of each variant) on **both** the `Qwen3.5` BPE
      subword stream and the `TextScore2DomainTokenizer` token stream,
      asserting `>= 99.0%` of `synth_val` ground-truth crops pass both stages
      on both token streams within `(768, 3,072)`.
2. **W8 decoding bounds, leak-free calibration and `TRAIN_DEV` matrix:**
    - **Token-cap parameterization (`768` per measure, `3,072` per system):**
      opt-in W8 decoding sets `max_measure_tokens = 768` and
      `max_system_tokens = 3,072` (verified via `token-cap-audit.json` above,
      while `decode_piece_systems_blind` separately enforces `<= 3` total beam
      candidates per crop under `resume_after_gap=True`), preserving
      `(192, 1,536)` as the default for W6/W7 callers.
    - **Mandatory fold-excluded calibration before `FreezeFlags`:** on **every**
      `TRAIN_DEV` branch evaluation below (`0` `TEST` touches), each held-out
      fold `f in {0, 1, 2, 3}` maps blind raw confidences through a Platt
      calibrator strictly excluding fold `f` **before** computing and sealing
      `<= 10%` / `<= 20%` draft flags (`FreezeFlags` before `Reveal`):
      synthetic-only branches (`W8-0`, `0%` control, synthetic `GRPO`) fit fold
      `f`'s calibrator on their own outer folds `{0, 1, 2, 3} \ {f}`, while
      `REAL_TRAIN`-adapted branches (`25%`, `50%`, `100%`, `gated_silver`) apply
      either W8-0's `{0, 1, 2, 3} \ {f}` synthetic-only calibrator (which saw
      zero `TRAIN_DEV` pieces in weights and excludes fold `f` in fitting) or
      two-fold-held-out `{0, 1, 2, 3} \ {f, g}` inner validation predictions
      when fitting a branch-specific calibrator, so zero outer-fold `f` label
      ever enters pre-`Reveal` calibrator fitting or flag ranking within fold
      `f`; post-`Reveal` branch comparison and final candidate selection then
      aggregate those frozen out-of-fold outcomes across `f in {0, 1, 2, 3}`.
    - **`TRAIN_DEV` matrix across `4`-fold plate-group-disjoint
      `TRAINDEV_FOLDS_4` (`G5`, `G6`, `G1+G2`, `G4+G7`, where fold `1` `G6`
      also isolates `book2` as a held-out book cohort):**
        1. **W8-0 `(768, 3,072)` zero-retrain baseline:** evaluates frozen
           `Qwen/Qwen3.5-2B 50k` + `MonkeyOCRv2-S 50k` (single-reader and
           two-reader routed/union-max) on `16`-piece `TRAIN_DEV` to isolate the
           token-cap effect from weight updates.
        2. **4-fold `REAL_TRAIN` learning curve (`0% / 25% / 50% / 100%`, `#1500`
           Q1 & Q7):** across the `4` plate-group-disjoint folds, extracts
           `REAL_TRAIN` (`{0,1,2,3} \ {f}`) with `training_voices=True` and
           token-level `open_reading_masks` loss masking, interleaving
           `REAL_TRAIN` (`0%` matched-step synthetic control, `25%`, `50%`,
           `100%` of fold `REAL_TRAIN` systems) with
           `w6-crops-50k/synth_train` replay (`3:1` synthetic-to-real ratio,
           cosine `lr = 1.5e-5`, `120` optimizer steps) from the frozen `50k`
           parent and scoring each fold model on held-out `REAL_VAL` fold `f`
           using fold-`f`-excluded calibration as specified above (reporting
           both pooled `TRAIN_DEV` and held-out `book2` fold `1`).
        3. **Gated-silver ablation (`#1500` Q2):** compares `100%` `REAL_TRAIN`
           accepted-gold replay against `100%` `REAL_TRAIN` augmented with
           strictly `REAL_TRAIN`-confined `draft.musicxml` slices that pass
           `parse_document` + `validate_document` and have zero unmasked
           disagreements with blind W8-0 (`REAL_VAL` and `TEST` excluded; model
           agreement never creates an evaluation label).
        4. **Reward-throughput benchmark, `200`-prompt GRPO variance probe &
           gated DAPO/GRPO (`#1500` §RL phase 2, Q5 & Q6):** benchmarks `100`
           system-level verifiable reward calls (`parse` + `validate_document` +
           `to_musicxml_text` + `musicdiff` `d_norm` / Layer-1 similarity), runs
           a `200`-prompt `G = 4` rollout probe (`temperature = 0.8`) on
           `w6-crops-50k/synth_train` measuring the fraction of prompts with
           within-group `std(R) > 0`, and — only if `>= 10%` of probed prompts
           exhibit `std(R) > 0` — runs bounded token-normalized DAPO/GRPO (`G =
4`, `beta_kl = 0.01`, `<= 200` steps on `0.25 * parse_valid + 0.30 *
duration_valid + 0.15 * clean_eos + 0.30 * (1 - d_norm)`) gated
           strictly against its SFT parent on `4`-fold `TRAIN_DEV` (`no W2
category regression` as defined below and improved valid-system / L1
           / second-reader metrics).
        5. **Intra-system measure-level `?(R)[candidates]` salvage & unique
           implicit-tuplet recovery (`--salvage-measures`, `#1499` / `#1500`):**
           after completing the unsalvaged `TRAIN_DEV` flywheel matrix above,
           opt-in `--salvage-measures` first resolves omitted/unnumbered
           (`simile`) beamed tuplets (`3:2`, `5:4`, `6:4`, `7:4`, and
           compound-meter `2:3`, extending `PrintedTuplets.als`'s one-beat
           `2..7`-eighth grouping model to single-beat or sub-beat equal-unit
           level-1 beams) into `actual:normal{...}` whenever closed level-1 beam
           groups admit an exhaustive unique beat-aligned measure-fill solution
           (or unique prior-measure / interior companion-voice disambiguation),
           restamps fresh-segment root `time:` headers (`segment_systems == ()`)
           when `>= 3` option-free non-`mrest` voice-bars before any explicit
           `time=` change agree by strict `> 50%` and `>= 2x`-runner-up
           majority on a canonical meter (`3/8`, `2/4`, `3/4`, `4/4`, `6/8`,
           `9/8`, `6/4`, `12/8`) with unambiguous compound-vs-simple grouping
           (running up to `4` RAM/VRAM-bounded concurrent `unshare -rn` GPU
           inference shards), and
           when a whole-system beam candidate still fails syntax or
           measure-duration validation on individual measures while `>= 1`
           sibling review-free measure in the same system validates cleanly
           within `max_measure_tokens`, preserves the validated measures and
           wraps only the failed or ambiguous measure(s) in `?(R)["cand1", ...]`
           timed review markers carrying deduplicated cross-beam candidate
           readings (`AssemblyStatus.NEEDS_PERSON`, keeping whole-score
           `Complete` delivery blocked and `to_musicxml` strict by assembling
           contiguous review-free measure sub-runs for MusicXML scoring and
           blind `draft.musicxml` alignment — keeping auxiliary `Arm B`
           `MonkeyOCRv2-S` whole-system review-free and routing two-reader
           discrepancies from hole-free primary whole systems before `?(R)`
           sub-runs — while pinning surviving bar slots so
           `?(R)` measures remain unaligned `insbar`-penalized against gold and
           excluded from `primary_aligned` in two-reader routing, reporting
           `fully_clean_systems`, `salvaged_review_systems`, and
           `review_marked_measures`); strictly gated on `4`-fold `TRAIN_DEV`
           (with `implicit_tuplet_recovery = true` recorded in the qualifying
           `w8-traindev-eval.json` and enforced by `"W8-pilot-final"`
           pre-registration and `Pilot.Issue`) against a `1:1` matched
           unsalvaged evaluation of the identical Arm A and Arm B checkpoints
           and decoding parameters (comparing `fully_clean_systems`, converged
           zero-error L1 measures, and `20%` second-reader recall with
           `passes_g2 == True`) before any `"W8-pilot-final"` pre-registration.
3. **Bounds, pre-registered `"W8-pilot-final"` `TEST` gate and cleanup:**
    - **Ledger & disk bounds:** every W8 start acquires `.w8-disk.lock`, shared
      `.w8-run-ledger.jsonl.lock` (used identically by `reserve_w8_run`,
      `Pilot.Issue`, and `Pilot.Recover`), and inherited
      `.omr-active-worker.lock` before accessing inputs, reserving a
      `2,000,000,000`-byte (`2 GB`) per-run write allowance within a
      `60,000,000,000`-byte (`60 GB`) hard `RUNS/w8-*` disk cap and `fsync`ing
      `started` in `DOWNLOADS/w8-run-ledger.jsonl` within **`<= 5`
      `setup_venv`** (`1,800 s`), **`<= 40` `train_gpu_w8`** (`14,400 s` = `4.0
h`), **`<= 35` `eval_traindev_w8`** (`unshare -rn`, `300 s`/system-crop
      heartbeat), and **`<= 1` `pilot_test`** (`"W8-pilot-final"`, `unshare
-rn`, `300 s`/system-crop heartbeat) starts (`0` refunds on failed/aborted
      starts).
    - **Single conditional `"W8-pilot-final"` `TEST` pass (`pilot_touch_index ==
2`, preserving touches `3..5 / 5`):** if and only if the `TRAIN_DEV`-selected
      W8 candidate strictly beats `w7-traindev-formal-4` (`w7-traindev-eval.json`
      `edb7880e...`, `raw-system-predictions.json`
      `0c557268d20ddb8d89cbfb5b635c79b2cf049a416c79b6c56a2033d205d6c451`) on
      `TRAIN_DEV` (`> 98 / 882` converged zero-error L1 measures with `>=
0.320225` converged L1 `20%` second-reader recall, OR `> 0.320225`
      converged L1 `20%` second-reader recall with `>= 98 / 882` converged
      zero-error L1 measures) **and** achieves `passes_g2 == True` (`recall_drop
<= 0.05`) on every `"ok"` group in `stats.g2_recall_table(cand_pieces,
w7_base_pieces)` (`T01_G2_GROUPS`: `P1` `pitch`+`chord_membership`, `D3`
      `voice`, `L2` `slur`, `X1` `accidental`, `L3` `articulation_fermata`, `L1`
      `tie`, `N2` `hairpin`, `N6` `fingering`, where `w7_base_pieces`
      reconstructs the `arma_resumed` arm of `w7-traindev-formal-4`
      `raw-system-predictions.json` `0c557268...` on
      `EXPECTED_TRAINDEV_PORTABLE_SHA256` `d52fbea0...` under `comb_dp_blind` +
      `partition_oracle_systems` + `_piece_table_from_score(...,
l1_converged_only=True)`, leaving groups with `0` unmasked elements
      `"unavailable"`),
      fit its production out-of-fold Platt calibrator (training the single
      `100%`-`TRAIN_DEV` production checkpoint under `train_gpu_w8` if a
      `REAL_TRAIN` regime wins), write immutable
      `w8-pilot-final-preregistration.json` pinning exact `SHA-256` digests of
      the candidate checkpoint(s), production calibrator, `g2_recall_table`
      output, decoding/alignment parameters, and frozen `TEST` metadata
      (`overlay-qa.json` + `req012-private-manifest.json` `968fcdac...`), and
      acquire the sole authoritative `TEST` lease via
      `issue_authoritative_pilot_test_lease` (`Pilot.Issue` targeting
      `w8-run-ledger.jsonl` under `.ledger.lock` + `.w8-run-ledger.jsonl.lock`,
      enforcing inside `Pilot.Issue` both `expected_spent_pilot == 1` and `0`
      prior `pilot_test` starts in `w8-run-ledger.jsonl` before appending line
      `8` as `pilot_touch_index == 2` and mirroring `kind = "pilot_test"`, with
      crash recovery via `Pilot.Recover` and zero touch or start refunds).
      Freeze blind flags before `Reveal` on the `7` `TEST` pieces (`23` pages,
      `111` systems, `432` measures) and report strictly aggregate `TEST`
      metrics (`0` per-piece `TEST` figures); if no W8 branch clears the gate
      over `w7-traindev-formal-4`, `0` `TEST` touches are spent.
    - **Stop conditions, model locality & retention:** stops immediately (exit
      `2`) on dirty git tree (formal runs), `SHA-256` lock/ledger drift, kernel
      fallback warning in `w8-gpu-venv`, worker timeout, or cap exhaustion.
      W8 kept real-adapted weights strictly local and unpublished. See the
      [private inference boundary](requirements.md#additional-w9c-development-backends)
      for subsequent use outside W8. All public reports pass standalone
      `scan-public-report` (`OMR-REQ-015`).
      Settled `w8-download-ledger.json` and `w8-run-ledger.jsonl` are retained
      permanently without reset or deletion alongside W1–W7 ledgers; `RUNS/w8-*`
      directories are retained unless explicitly deleted by the owner after
      closure.

## W9 recognition and model evaluation protocol

Under the active W9 Delivery Wave grant
([PR #2298](https://github.com/hcoona/three/pull/2298) in
[`docs/delivery-wave.md`](../../../../../docs/delivery-wave.md)) and
[OMR-REQ-034](requirements.md#omr-req-034-w9-recognition-and-model-evaluation),
`sheet_music_omr` executes the original W9 (`#2281`–`#2284`, `#1499`)
experiments on the repository owner's WSL2 RTX 4090 (`24 GiB`, `local_gpu_only`)
workstation.

The campaign prioritizes correct transcriptions and additional true errors
found at the same review load. GPU time, wall time, and peak memory are
reported separately and inform scheduling and deployment feasibility. The W9
requirements and this protocol must be accepted on `main` before external
fetches or private-input runs.

1. **Preserved W1–W8 state, locked external models and `100 GB` download ledger:**
    - Verify read-only by full `SHA-256` all `12` settled W1–W8 ledgers: the
      `10` W1–W7 ledgers verified in W8 (with `w2-touch-log.jsonl` now frozen
      across lines `1..8`, `SHA-256`
      `f87b4bfaa1644bf36c6bf5b0723626d858a0567a87e9c4a6814a6eda62d3eab6`,
      `2 / 5` cumulative pilot `TEST` touches spent), plus settled
      `w8-download-ledger.json`
      (`faf3c176c49208ae1e417773afbd5066fbeb5f3f389c9a2de6a9255f0a62b783`) and
      settled `w8-run-ledger.jsonl`
      (`31010cf715e034704405e725d6b43c9a9b7753ddef23257f9f7cc5c4b5d602d8`, `78`
      lines), alongside `w6-crops-50k/summary.json` (`b0f3cf6e...`),
      `EXPECTED_TRAINDEV_PORTABLE_SHA256` (`d52fbea0...`), and
      `DOWNLOADS/w8-built-wheels/build-manifest.json` (`96e9449a...`), keeping
      all prior virtual environments (`w6-*`, `w8-gpu-venv`) untouched.
      Use the verified read-only `w8-gpu-venv` for W9 workers. Bind the
      executable, installed package versions, CUDA runtime and driver,
      device, and source commit/tree to formal run records. Before
      training or evaluating a new family, verify its native offline
      processor, forward pass and decoding on a synthetic fixture.
      Recheck on relevant environment drift and stop if required
      compatibility or CUDA kernels cannot be verified.
    - `setup-w9-models` fetches only commit-, size-, and `SHA-256`-locked
      permissive metadata and `.safetensors` weights admitted in
      `W9_MODEL_METADATA_LOCKS` and `W9_MODEL_WEIGHT_LOCKS`
      (`training/asset_locks.py`) with `trust_remote_code=False`, metered under
      persistent `DOWNLOADS/w9-download-ledger.json` (`<= 100,000,000,000`
      bytes = `100 GB` `4x` retry ceiling, reserving `expected_bytes` before
      HTTPS transfer, charging partial/failed reads, and reusing verified cached
      files at `0` new bytes):
        - `zai-org/GLM-OCR@2e85a62840ccac27daa451df36c736c4636b8628` (`MIT`, `8`
          metadata files + `model.safetensors`, `2,650,579,464` B, `SHA-256`
          `a16eb0de...`, native `glm_ocr` + `Glm46VProcessor`, `24`-layer
          `CogViT` `28x28 px/token`, `16`-layer GQA, `59,392` vocab);
        - `lightonai/LightOnOCR-3-4B@b71010f095dc3735de7ee6b9969bff8f8f50b39a`
          (`Apache-2.0`, `10` metadata files + single `model.safetensors`,
          `9,078,620,536` B, `SHA-256` `6b0dab74...`, native `qwen3_5`);
        - matched Track B2 control
          `Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`
          (`Apache-2.0`, `10` metadata files + `2` `.safetensors` shards +
          `model.safetensors.index.json`, `9,319,904,292` B, native `qwen3_5`).

        Cached W6/W8 checkpoints (`Qwen/Qwen3-VL-4B-Instruct@ebb281ec70`,
        `PaddlePaddle/PaddleOCR-VL-1.6@132c45f52c`, `Qwen/Qwen3.5-2B@15852e8c16`,
        `PekingU/rtdetr_v2_r18vd@5650961749`, and settled W8 checkpoints) are
        reused locally at `0` new download bytes.
2. **Local high-resolution re-cropping, training/inference efficiency and
   experiment tracks (`0` `TEST` touches):**
    - **Zero-render `300 dpi` high-resolution re-cropping (`recrop-w9-highres`):**
      re-crops all `w6-crops-50k` `synth_train` (`45,004`) and `synth_val`
      (`5,001`) systems from already-staged `w6-slice-a-package-formal-6`
      `assets/pages/` (`14,569` degraded `~300 dpi` page PNGs) and
      `page-boxes.jsonl` at `14.0` and `21.0 px/staff-space` with the same
      source boxes, example identities, labels and split membership (`0` new
      MuseScore or Verovio renders). The same inputs may reuse the existing
      `14.0 px` crops if their geometry and provenance match. Optionally
      generate matched single-measure zoom-in crops
      (`24.0 px/staff-space`, `+/- 15%` horizontal context padding) from
      `page-boxes.jsonl` `class_id=1` measure boxes aligned to `target_text_v2`
      `MeasureBlock`s. Use the same blind `comb_dp_blind` boxes across scales
      and report source, cropped, and processor-output geometry, including
      effective staff spacing, vision token counts and clipping or tiling.
    - **Baseline replay and controls:** on the pinned `TRAIN_DEV` split,
      replay the saved W8 `formal-5` predictions through their original
      scoring and routing, then pass the same saved predictions through
      the W9 candidate-scoring entry point in W8 compatibility mode.
      Reproduce `326 / 882` converged and `476 / 1,601` all-measure zero-error
      L1 counts and `65 / 178` converged L1 errors caught at `20%`. Use
      per-fold floor rounding for both flag budgets, yielding `159` flags
      at `10%` and `319` at `20%` across the four folds. Match the exact
      flag sets against the historical freeze artifact authenticated by
      the pinned W8 report's `frozen_flags_before_reveal_sha256`. Verify the
      original Arm A calibration inputs against `arma_oof_calibrators_sha256`
      and use W8's frozen Arm B calibrators. Reuse the historical split,
      assembly, disagreement and clean-primary routing settings. Match
      reference support and recall for all eight G2 groups. Use the pinned
      evidence and
      [W8 report](https://github.com/hcoona/three/issues/1500#issuecomment-7421824699)
      to check the replay. Resolve discrepancies in scoring, alignment or
      candidate identity before using those measures for selection.
    - **Track A (`#2281` / `#2283` / `#2284`):** first hold the W8 checkpoints
      and crop boxes fixed. Compare W8 decoding with one change at a time:
      lossless cross-beam stitching, blind header consensus after a gap,
      and targeted zoom on existing `?(R)` slots. Compare any recovery of
      wholly abstained systems separately, with blind measure localization
      and full assembly validation. Score the same full gold-measure
      universe for both arms after `Reveal`, including neighbouring
      measures that were originally correct, with the same alignment and
      fail-closed rules. Count wrong-to-correct and correct-to-wrong
      transitions on that universe. For baseline review slots, separately
      count slots still requiring review and incorrect readings released
      without a flag, resolving corresponding slots through the same
      alignment.
      Defer online BPE duration-grammar masking until implicit tuplets and
      carried durations can be handled safely.

        Then cross matched `14.0` / `21.0 px/staff-space` inputs with legacy /
        expanded `Qwen3.5-2B` LoRA targets. Start each cell from the same
        pre-adaptation base and match train/validation examples, data
        mixture, optimizer schedule, example exposure, decoding and seeds.
        Record the actual trainable modules and gradients or weight deltas
        for the added targets. Study longer synthetic warm-up, `3–5` epochs
        of `REAL_TRAIN`, MuseScore oversampling, gated silver and zoom crops
        as follow-up contrasts after the scale and target comparisons. Select
        checkpoints by a fixed training schedule or an inner real validation
        split. Record synthetic validation loss for diagnosis.

    - **Track B1 (`#2282` / `#1499`):** compare a primary reader alone,
      adapted `GLM-OCR` and `PaddleOCR-VL-1.6` individually, and each
      heterogeneous pair with the primary. Keep the draft, scored cohort
      and exact flag budget fixed. Treat cross-model corroboration for
      replacing a `?(R)` slot as a separate decoding intervention.
    - **Track B2 (`#2282`):** compare the selected 2B recipe with
      `Qwen3-VL-4B-Instruct` and `LightOnOCR-3-4B` using the same folds,
      target representation, example exposure and validation rules. Include
      `Qwen3.5-4B` as the matched same-family control for `LightOnOCR-3-4B`.
      Match crop geometry, decode policy, optimizer schedule, mixture and
      seeds across that pair and fix the comparison before scoring any
      4B arm. Report the net
      effect of starting from the OCR-adapted checkpoint under this OMR
      adaptation recipe. The comparison estimates the aggregate effect of
      the checkpoint differences, including any differences besides OCR
      post-training.
    - **Efficiency controls:** compare the incremental Verovio BPE mask
      exactly with the reference on representative and boundary-case
      sequences. Compare chunked `lm_head` loss and gradients, single-pass
      processor outputs, and CUDA arithmetic changes with their references
      at the applicable precision. Report measured throughput and peak
      memory. Check batched versus single-piece decode parity at the same
      search settings. Evaluate greedy-first separately against beam
      search on the same pieces, including grammatically valid wrong
      notes that would skip fallback.
    - **Fold isolation and selection:** reuse `TRAINDEV_FOLDS_4` with
      plate-group separation, including the held-out Book 2 fold. Keep the
      outer fold out of fitting weights, silver admission, checkpoint or
      hyperparameter selection within the fold, confidence calibration and
      routing settings. For a real-adapted reader, use a fold-excluded
      synthetic-only calibrator or inner out-of-fold predictions from
      models trained without both the outer and inner held-out folds.
      Apply the same rule to each secondary reader and any learned router.
      Seal flags on the held-out fold before `Reveal`. Record the planned
      contrasts, fixed settings and candidate selection rule before the
      corresponding runs. Rank drafters by converged zero-error L1
      measures, checking all-measure results and G2. Rank second-reader
      policies by L1 errors found at the fixed `20%` budget, reporting the
      `10%` result for context. Retain eligible full configurations that
      trade off drafter quality against second-reader recall for the pilot
      decision. Report ties at the available resolution. Treat repeated
      exploration on the four folds as development evidence.
    - **Quality and review workload:** report primary W2 L1/L2 on the
      fixed converged and all-measure cohorts, keeping failed and
      unaligned cases in the applicable denominators. Report per-category
      G2 support and results, grouped notation diagnostics, clean versus
      salvaged systems, outstanding review markers, and L1 errors on
      unflagged readings. For comparison with [W8 #2281](https://github.com/hcoona/three/issues/2281),
      count aligned measures with zero errors across the eight core
      categories (`pitch`, `chord_membership`, `rhythm_rest`, `voice`,
      `accidental`, `clef`, `key_signature`, `time_signature`). Report the
      aligned-measure denominator and full alignment coverage alongside
      this rate (W8 `723 / 1,043` zero-error, `1,043 / 1,601` aligned).
      Report any nine-category diagnostic including `tie` separately.
      For the second-reader task, flag the fixed
      initial agent draft and report the exact flag count and draft
      denominator, target error count, caught count, and true errors
      gained or displaced by each comparison at `10%` and `20%`. Compute
      the attainable recall after `Reveal` from the scorer's catch mapping
      under the same per-fold budget, counting each caught gold measure
      once even when multiple flags cover it.
      With one-to-one catches, the `86` flags and `198` wrong measures in
      the [W2 historical result](https://github.com/hcoona/three/issues/1489#issuecomment-7108805391)
      admit at most `43.4%` recall. Use the [W2 GO reference](evaluation-protocol.md#statistical-estimators-review-pass-model-and-gates)
      where the target is attainable and retain the original recall for
      comparison with W8. Report paired differences by fold and uncertainty
      by resampling whole pieces, with a leave-one-piece-out sensitivity
      summary for the selected candidate.
3. **Execution hygiene, conditional `"W9-pilot-final"` `TEST` gate and cleanup:**
    - **No artificial local caps; strict hygiene and single `TEST` cap:** local
      re-cropping, offline `unshare -rn` GPU training (`28,800 s` per-run
      timeout), and offline `unshare -rn` `TRAIN_DEV` evaluation
      (`300 s`/batch heartbeat timeout) with read-only private inputs
      impose no run-count, retry, or disk-byte caps, while writing immutable
      `run-manifest.json` / summary records under `RUNS/w9-*`, enforcing
      symlink-free external roots, killing worker process groups on timeout,
      and cleaning `scratch/` in `finally:`.
    - **Single conditional `"W9-pilot-final"` `TEST` pass (`pilot_touch_index == 3 / 5`):**
      permitted **only if** the `TRAIN_DEV`-selected W9 candidate strictly
      beats qualifying W8 `w8-eval-100pct-silver-salvage-formal-5`
      (`w8-traindev-eval.json`
      `8b2675e7658fc20e5d22b83faf44d5ab5bbaa2dc349c55d7683076abc0c59add`,
      `raw-system-predictions.json`
      `4cdc1e8be5b2d46716f2672ec0d7d9371dc4b3f6726a0544b9abb76e1e5ade94`) on
      `4`-fold `TRAIN_DEV`. Compare integer counts from fixed support.
      Require at least `326 / 882` converged zero-error L1 measures and at
      least `65 / 178` converged L1 wrong measures caught within the
      `319`-flag budget, with at least one numerator strictly greater.
      Use rounded recall for display. Also require `passes_g2 == True`
      (`recall_drop <= 0.05`) on every `"ok"` group in
      `stats.g2_recall_table(cand_pieces, w8_formal5_pieces)`. Require the full
      expected split and matching G2 reference support. Take both scores
      from the same identified configuration, including its reader ranking
      and routing policy. Record the paired differences, fold and piece
      sensitivity, and changes in unflagged errors before deciding whether
      the evidence warrants the pilot. Default to deferring the pilot
      when the only improvement is one additional correct or caught
      measure. Check whether the gain survives removing the piece with
      the largest contribution and how often a wrong reading loses its
      review flag. Obtain the pre-pilot independent evidence review and
      record the repository owner's pilot disposition in the W9 work
      carrier before acquiring the lease.

        Refit the selected recipe on full `TRAIN_DEV` and fit the production
        confidence mapping for each reader from the corresponding out-of-fold
        predictions under the selected calibration recipe. Bind the qualifying
        evaluation, fold checkpoint and input provenance, full-data refit
        manifests and checkpoint digests, per-reader calibration, routing
        and flag ordering, preprocessing, token/beam limits, and decoding
        policy in immutable `w9-pilot-final-preregistration.json`. Exercise
        the same selection and evaluation path on fixtures through
        `FreezeFlags` and scoring. Include a positive fixture where the
        union ranking wins and the final path executes that ranking using
        each reader's own calibration. Verify that changing the winning route,
        swapping a reader or its calibration, or dropping a fold causes
        rejection before lease issuance. `run-w9-pilot-final` verifies these
        bindings and acquires the sole authoritative `TEST` lease via
        `issue_authoritative_pilot_test_lease` (`Pilot.Issue` targeting
        `DOWNLOADS/w9-pilot-ledger.jsonl`, enforcing `expected_spent_pilot == 2`
        and `0` prior `pilot_test` starts in `w9-pilot-ledger.jsonl` before
        appending line `9` as `pilot_touch_index == 3`, keeping lines `1..8`
        bit-identical and touches `4..5 / 5`, crash-reconciled via `Pilot.Recover`
        with zero refunds), freezes blind flags before `Reveal` on the `7` `TEST`
        pieces (`23` pages, `111` systems, `432` measures), reports strictly
        aggregate `TEST` metrics, and passes `scan-public-report` (`OMR-REQ-015`)
        before publication. Real-adapted weights remain unpublished and local
        subject to the [private inference boundary](requirements.md#additional-w9c-development-backends).
        `w9-download-ledger.json` and `w9-pilot-ledger.jsonl` are
        retained permanently alongside W1–W8 ledgers.

## W9c matched data comparisons

For [#2283](https://github.com/hcoona/three/issues/2283), apply the
[paired qualification protocol](synthetic-protocol.md#w9c-paired-score-and-image-qualification)
and all W9 development safeguards. The extension permits no pilot,
`TEST` access, deployment or automatic release. Use the cached local
`Qwen3.5-2B` and read-only, fold-isolated `TRAIN_DEV`. For an additional
backend apply the [separate scope and checks](#w9c-development-backends).
Retain existing baselines unchanged. Keep subsequent owner corrections in a
separately versioned review queue outside the frozen comparisons.

### Fresh PDMX controls

For fresh intake only, start each matched training arm from the same
verified cached Qwen3.5-2B base and identical adapter initialization.
Do not resume an earlier OMR adapter, optimizer, scheduler or training
order. Bind actual base and initial tensor hashes. Record any unknown
base pretraining exposure. Keep all new work assignments fixed across
engines, image versions, training stages and folds. Reserve monitoring
groups for training diagnostics and use disjoint synthetic evaluation
groups for the qualification decision. Record known prior use of these
works even when starting from base. Rerendering does not create a new work.

Use the same source content, annotations, common supervision and realized
example order within each contrast below. Derive each registered scan from
the shared pre-render canonical score digest, run seed, layout round,
page and view index. Keep page-level parameters independent of raster-size
noise draws and worker order. Record and replay the seeds and output hashes.
Keep one page transform across its systems. Retain the clean control.
Use the same page-spacing estimate procedure and rectangular crop policy
for both views. Report rejected pairs and image-token differences.

W8 remains a historical system benchmark. A comparison to W8 changes the
training population and checkpoint history as well as the image pipeline.
Attribute effects of engraving or scan augmentation only within the new
matched comparisons. Preserve all historical W9 development denominators,
review budgets, safety checks and the prohibition on `TEST` evaluation.

### Within-engine coverage

For fresh PDMX, a training population may include independent
[within-engine pairs](synthetic-protocol.md#qualify-the-actual-image-and-target-together)
from either eligible renderer. Pair clean and scanned views of each
native system. For this comparison only, replace cross-engine mask
intersection with the unchanged mask of that rendering on both sides.
Apply all shared supervision, token, visibility and loss checks to
these two views. Do not enable a disabled category or ignore a failed
pair. Keep the engine contrast on the original matched intersection.

Freeze the work sampling rule, engine mix and exposure cap before
fitting. Do not give extra work weight merely for having two layouts.
Report sources, distinct works, usable systems, measures, supervised
positions and exclusions per engine and view. Compare clean against
scanned inputs on the identical ordered slots, including the same
engine choices. For a mixed training run outside that contrast, draw
only from qualified pairs and report the configuration descriptively.
Differences in layout, masks or work mix preclude an isolated engine
claim. Keep the held-out evaluation and real-data progression gates
below. A feasibility run with insufficient support cannot advance.

For the optional [single-system layout](synthetic-protocol.md#one-grand-staff-system-per-page),
qualify clean and scanned views **within the same physical layout**.
Require exact non-image prompts, targets, effective supervision and
true coordinates between those views. Never substitute the ordinary
page numbers or pair across layouts. Hold the layout schedule fixed
in a scan comparison and cap exposure across layouts of the same work.
Keep the cross-engine intersection unchanged.

First report fitting-only feasibility. A change in page numbering,
headings, spacing or scan fields can affect the comparison between
layouts. Do not attribute that difference to cropping alone. Before
fitting, freeze the mix, support and advancement criteria. Include
ordinary multi-system pages and cross-system continuations in the
work-disjoint synthetic qualification. Keep the existing real-page
evaluation and safety gates. No mixture or transfer benefit follows
from a layout diagnostic.

### Shared comparison procedure

For these matched synthetic slots only, retain both original W6 masks
and derive a separate common mask by intersecting enabled categories.
Apply that same mask to both engines in both arms, including single-engine
controls, for training and paired synthetic diagnostics. Never enable an
unsupported category. Exclude pairs containing unsupported marks, missing
mask keys or inseparable disabled continuations. Preserve required initial
clefs and the original real-data scoring denominators.

Before fitting, verify the effective loss on each side using the native
processor, tokenizer and loss path. Match assistant token IDs, supervised
positions relative to the assistant boundary and the set of allowed logits
at every such position, including context-dependent subword exclusions.
Bind both source masks, the derived mask and the measured position and
vocabulary digests. Test that changing only one allowed continuation
rejects an otherwise identical pair. Exclude mismatches from both arms
before freezing the order. Stop on any discrepancy during replay.

1. Before each contrast, freeze the source and work rosters, exclusions,
   starting checkpoint and its exposure history, code and environment,
   target and crop digests, ordered slots, seeds, optimizer resets,
   update count, final checkpoint rule, reader and calibration settings,
   outcome definitions and stop rules. Log actual parent tensors, consumed
   slots, supervised token counts and masks. Check that printed digits
   have active targets and deliberately masked positions are ignored by
   the loss. Fail on missing lineage, failed controls, order drift or
   differing targets for a nominally matched slot.
2. Separate checkpoint history from data changes. For the rendering
   contrast, compare one fixed eligible engine with a preassigned balanced
   mix on the same accepted paired slots. Match the clean images' content
   and layout constraints. For the scan contrast, keep the engine schedule
   fixed and substitute the registered Tier R version of each selected
   clean slot. Keep total examples, work exposure, labels, training schedule
   and decoding fixed within a contrast. Report unmatched coverage and
   token or compute differences. Analyze any change to source composition
   or supervision as a separate intervention.
3. First verify the qualified comparison on synthetic works held out from
   fitting and monitoring, with both engines and clean and degraded views.
   Report prior panel reuse. Freeze the minimum paired support and the
   rule for proceeding to real development evaluation before fitting.
   If support fails, report feasibility only. Keep unsupported categories
   and unknown visibility out of positive evidence.
4. Apply W9 four-fold calibration, flag freezing, scoring, G2 and paired
   uncertainty rules to the same complete configuration. Reconcile the
   W8 control and both budgets first. Include all failed systems and
   unaligned measures, list gained and displaced catches, and distinguish
   newly unmarked wrong readings from unresolved mappings. Report full
   and converged results, effect by work and sensitivity to removing each
   work. A synthetic improvement alone cannot establish real transfer.
   Retain private receipts and review only privacy-scanned aggregates.
5. For separately sampled correction sessions, record active minutes to
   check, edit and verify a passage, the number of written measures and
   unresolved readings. Report total active minutes per `100` measures
   alongside reviewer and task type. Separate targeted checks and model
   estimates from timed human sessions. Do not extrapolate from a queue
   selected for difficult cases.

## Check the frozen piano reader before opening any exercises

For [#2283](https://github.com/hcoona/three/issues/2283), the intended
comparison is a frozen first reading of **both** versions of each edit
at the [original-size known positions](synthetic-protocol.md#compare-original-and-resampled-inputs-at-known-positions).
A reader that always reports a tie can get every tied example right and
still fail every pair. A reader that exchanges the two answers changes
with the edit but also fails every pair. Neither example tests learning.

**This procedure covers the metadata check only.** Require this procedure
and the specific [Delivery Wave](../../../../../docs/delivery-wave.md) entry
independently reviewed and accepted on `main` before implementation,
private access or execution. Do not mount or read the exercise panel,
weight payloads, predictions, scores, prior ledgers or `TEST`. Do not
start the reader environment. Published method descriptions and a
successful replay of saved predictions cannot establish availability of
the trained reader.

### Identify one reader, not a family of models

Use the [historical P](https://github.com/hcoona/three/issues/2283#issuecomment-7978366837):
W8 Arm A fold 0 best, full `REAL_TRAIN` fraction with gated silver, on
`Qwen/Qwen3.5-2B@15852e8c16360a2fea060d615a32b45270f8a8fc`. Do not substitute
the W6 synthetic parent, another fold, the production refit or the bare
base. The [W8 report pin](#w9-recognition-and-model-evaluation-protocol),
[training lineage checks](../src/sheet_music_omr/training/w8_runner.py)
and [base locks](../src/sheet_music_omr/training/asset_locks.py) identify
what to look for. Do not select a reader from its answers.

1. Before access, bind a private allowlist of the already staged report,
   local provenance indexes, release locations and CPU installation
   metadata on the owner's designated machine. Freeze independent
   expected digests, inventory membership, tools and decision rules.
   Use the W8 `formal-5` evaluation report only after verifying its full
   SHA-256. Read only the lineage and settings needed to identify the
   reader. Require the registered run, recipe, fold separation, verified
   lineage and W6 Arm A parent. Extract the exact configuration and
   adapter file digests from `evaluated_arma_checkpoints_sha256["0"]`.
2. Reconcile that pair with the predeclared local inventories. Only
   inspect authenticated checksum lists and file metadata indexes in
   already local control bundles. Do not open data packages, reconstruct
   any archive, follow paths from an index, list unrelated files or
   expose individual names. Match the adapter digest first. Require a
   matching configuration in the same best checkpoint and establish the
   corresponding fold training summary and parent binding. A configuration
   match alone, a directory name or two files from different checkpoints
   cannot pass. Separate an indexed copy from a staged one. Check only
   approved staging locations and regular-file metadata against the
   authenticated declarations. Do not hash or deserialize weight files
   at this stage.
3. Only given the required trained checkpoint records and staged file
   metadata, reconcile the base and processor inventory with both model
   locks and check for a trusted, installed local CPU stack by its
   installation metadata. Require the locked versions and complete
   dependency declarations, not just import names. Do not activate a
   virtual environment, import its packages, read wheel payloads or use
   a writable legacy installation. A metadata match is not a byte check,
   loading test or working CPU inference path.

Keep separate counts of required, recorded, co-located and staged
components. Demonstrate rejection of a wrong fold, partial pair,
cross-directory pairing, inconsistent digest or size, unsafe path and
missing inventory. Include a matching control and an indexed but
unstaged checkpoint. Use only invented metadata for these controls.
Reject unresolved identity, membership or permissions. A valid inventory
without a required match establishes a gap **only in the named scope**.
A missing or unverified inventory does not establish absence.

### Stop before model loading

Use a clean accepted source, offline local CPU, pinned inspection tools
and a fresh private root outside worktrees. Isolate workers with empty
credential state, no external network or GPU, read-only inputs and tools,
and private outputs and temporary space only. Limit each worker to
300 seconds, kill and reap the tree on timeout and confirm cleanup.
Verify bindings before and after use. Stop on a missing prerequisite,
failed control, tool error or uncertain provenance, safety, isolation
or integrity. Preserve the first stop and distinguish unchecked steps
from failed ones. No search beyond the allowlist, acquisition, installation,
restoration or automatic retry. Leave old runs and ledgers unchanged.
Retain results and failures privately, with independent review of the
local disposition. Public discussion covers method and authority only.

Stop even on a metadata match. Require a separately reviewed and accepted
procedure for actual asset verification and native non-panel controls,
with independent verification of identity, safety and isolation before
loading. Require verified readiness and an accepted comparison procedure
before accessing the panel. Preserve existing W9 safeguards. Neither this
check nor the previous input checks authorize training or scoring.

A later comparison must retain the complete roster, original holds and
all failures. Use no draft, feedback, reference header or reference carry.
Start each version independently; only its own preceding predictions may
supply context. Check actual processor inputs, seal all first choices and
gaps before revealing answers, and compare each side with its own print.
Distinguish correct attacks and continuations, both ends, neighboring
content and complete assembly from a change in output alone. Missing
readings cannot pass. If the reader never runs, there is no score.

## Recover one frozen reader without loading it

For [#2283](https://github.com/hcoona/three/issues/2283), this is a
**separate file recovery**, not a retry of the
[metadata check](#check-the-frozen-piano-reader-before-opening-any-exercises).
Require a specific active [Delivery Wave](../../../../../docs/delivery-wave.md)
grant and this procedure, each independently reviewed and accepted on
`main` before implementation, private access or execution. Use only the
owner's designated local legacy package and its minimum trusted provenance.
Do not extend any snapshot, transfer allowance or campaign. Finding a
file in an index does not establish that it was recovered.

### Bind the three files before opening the package

Freeze a private allowlist outside worktrees: exact read-only inputs,
independent size and SHA-256 commitments, selected source and roles,
tools, bounds, output names, controls and stop rules. Use a clean
accepted source. Reject unsafe ownership or permissions, links, aliases,
nonregular inputs and drift. Never follow a name from an index, summary
or package into the filesystem.

1. Check the sealed provenance for the [preselected reader](#identify-one-reader-not-a-family-of-models).
   Verify the pinned W8 `formal-5` report in full before projecting only
   its identity, fold and recipe fields. Require the same verified lineage,
   distinct folds and fixed W6 Arm A parent. Bind the exact fold 0 best
   configuration and adapter digests, not a model family or another fold.
2. Authenticate the designated checksum list against its independent pin.
   Bind both the compressed package and its complete member index from
   that list. Require the previously committed, unique same-run match
   in that package: `adapter_config.json` and `adapter_model.safetensors`
   under the same best checkpoint, and that run's `flywheel-summary.json`.
   Require the exact roles, lengths and full digests for **all three**.
   A replacement summary can repeat the two correct hashes; its own
   independent binding is essential. Do not search for alternatives.

### Verify the complete stream and the selected bytes

Use the owner's offline CPU without credentials, GPU, reader environment
or network. Pin the inspection runtime and dependencies. Isolate workers
with read-only tools and inputs and only fresh owner-private output and
scratch space outside worktrees. Bound each worker to 300 seconds, kill
and reap the process tree on timeout and confirm cleanup. Retain private
progress and terminal records; recheck source, input and tool bindings
after use.

- Verify the full compressed length and SHA-256 **before** decompression.
  Bind the bytes actually consumed to the same commitment. Stream through
  the valid end of the archive, compression stream and physical file. Bound
  headers, member sizes, counts and total expansion in advance. Reject
  truncation, extra archives, ambiguous extensions or unexpected trailing
  data. Require the authenticated roster exactly once, matching effective
  names and lengths. Reject duplicates even after the third hit, unsafe
  paths, links, sparse files and other nonregular members. Skip unrelated
  bodies in the stream without interpreting, saving or logging them.
- Write only the three selected files under fixed, exclusive names. Never
  apply archived permissions or execute package content. Verify each
  length and digest on the stream and on readback. Treat weights as opaque
  bytes; never deserialize tensors. Treat configuration and summary as data,
  not instructions. Reject malformed or ambiguous JSON.
- Check the authenticated training summary against the
  [W8 training and lineage rules](../src/sheet_music_omr/training/w8_runner.py):
  require the flywheel training schema, Arm A, integer held-out fold zero,
  full real fraction, gated silver enabled, exact best and parent digest
  maps, and the report's four-fold recipe. Match the learning rate rounded
  to twelve decimal places, accumulation and step count. Reject wrong
  types, nonfinite values and missing bindings. This checks **one** fold
  against recorded facts, not the original four-fold training run.

### Keep a partial recovery from passing

Before private access, use invented packages to demonstrate a complete
match with unrelated bytes skipped, and rejection of wrong or incomplete
bindings, mismatched bytes, a late duplicate, unsafe members, broken
termination, a wrong fold or recipe and an interrupted write. Test that
no failure releases even a correct subset.

Require one complete read-only set with no extra files and an independently
checked terminal record before handoff. Never overwrite prior work.
Stop on any missing prerequisite, failed control, mismatch, tool failure
or uncertain rights, integrity, provenance, isolation or cleanup. Preserve
the first failure and unchecked steps. Clean up only this operation's
partial outputs; if cleanup is uncertain, isolate them and stop. No
automatic retries, acquisition, installation, inspection of music,
predictions or ledgers, `TEST`, cloud work or uploads. Leave prior records
unchanged. Keep all results and failures private, including aggregates;
independently review the local disposition. Public discussion covers
only method and authority.

Stop even on success. File identity does not prove runtime compatibility,
safe loading or recognition. This procedure does not permit model loading,
inference, panel access, scoring or training.

## Check CPU readiness without opening the piano exercises

For [#2283](https://github.com/hcoona/three/issues/2283), check **one**
[preselected reader](#identify-one-reader-not-a-family-of-models) on the
owner's local CPU. Require specific active [Wave](../../../../../docs/delivery-wave.md)
coverage and this independently reviewed procedure on `main` before
private access, acquisition or execution. These checks end at readiness.
Neither [file recovery](#recover-one-frozen-reader-without-loading-it)
nor a successful import proves that the trained reader runs.

This is a development check, not W6 provisioning, a W8 replay, a W9 model
download or a W9c fitting run. Preserve their locks, records, accounting
and gates. Do not use prior run or download ledgers, access an archive,
change an existing environment or spend against an old allowance.
If an applicable limit or its balance cannot be established, stop.

### Check installed software first

Freeze the clean source and private plan: designated installation roots,
inspection tools, CPU, memory and time bounds, direct requirements,
controls and refusal cases. Use the existing
[CPU wheel lock](../src/sheet_music_omr/training/asset_locks.py)
(`W6_LINUX_X86_64_WHEELS`, CPython 3.14, Linux x86-64), host and license
checks and [OMR-REQ-027](requirements.md#omr-req-027-clean-permissive-recognizer-and-page-detector-model-stack).
Inspect only the designated software metadata read-only, without starting
the candidate. Require an unambiguous CPU build and a complete compatible
dependency closure with independently verifiable installed bytes. A
CUDA build with the GPU hidden is not a CPU build.

Reuse a qualifying installation. Only an established gap in the designated
scope can justify new preparation. Missing packages in a scoring environment
do not prove absence elsewhere. Do not search beyond that scope or treat
uncertain provenance as permission to fetch. Record the exact gap and
obtain separate independent review of necessity, the allowed lock, installer,
isolation, dependency selection and controls before preparing software.

### Prepare isolated CPU software only if needed

Keep this step separate from all private data, model assets and results.
Use a fresh owner-private area outside worktrees. No credentials, user
configuration, inherited caches, project mounts or private inputs in the
network worker. Its only requests are anonymous HTTPS GETs to the exact
locked wheel URLs on `files.pythonhosted.org` and `download-r2.pytorch.org`.
Verify TLS and destination. No redirects, source builds, model files,
repository downloads, discovery requests or remote model code.

- Start from PyTorch and Torchvision CPU, Transformers, PEFT, Accelerate,
  Safetensors, Tokenizers, NumPy, Pillow and Jinja2. Add only required
  transitive runtime wheels from that same table using authenticated wheel
  metadata, version constraints and active host markers. Include any
  necessary locked metadata parser in the reviewed tools. Require unique
  names, versions, platform tags, licenses, sizes and full SHA-256s.
  Reuse verified local wheels where available. Record each request before
  sending and account for actual bytes, failures and partial reads. Bound
  the response by the locked length and reject any mismatch before use.
- Install only the verified set offline, with no index, dependency fetches,
  system packages or code from installation hooks. Prove the installed
  distribution set, file contents, metadata, active dependencies and native
  library resolution against the approved sources. Exclude unbound imports,
  executable startup files and unverified paths. Keep the verified runtime
  read-only for use. Demonstrate rejection of wrong builds, incomplete
  closures, wrong bytes and an unapproved source using invented inputs.

### Verify the staged assets and isolation before loading

Use only the designated read-only base and processor, recovered three
files and minimum sealed provenance. Reconcile the exact revision, license,
membership, sizes and full SHA-256s with **both** Qwen3.5-2B locks and
the independently bound recovery record. Check the tokenizer, processor,
template, shard index and all referenced tensors. Check the adapter
configuration, rank, target modules and unique compatible A/B pairs against
the pinned implementation. Validate Safetensors headers, names, shapes,
types, offsets and coverage without loading the reader. Reject omissions,
substitutions, links, unexpected files, ambiguous metadata, unsafe paths
or permissions. Never use a recorded path as an instruction.

Prove that only the verified code, libraries and designated files can
reach the reader. No home, network, credentials, GPU, package manager,
answers, panel or training inputs. Test isolation and rejection of missing
or substituted assets without a model. Require independent verification
of identity, safety, runtime and isolation **before** loading. Bind that
decision to the exact inputs, source and method; stop on drift.

### Run non-panel native controls

Use the actual [Arm A inference path](../src/sheet_music_omr/training/slice_b_worker.py)
and [processor](../src/sheet_music_omr/training/models.py) on CPU in
FP32 evaluation and inference mode. Use local files only, no remote code,
training, tiny fixture, quantization, manual processor substitution or
silent fallback. Check the native Qwen3.5 model, processor and tokenizer.
Require one active, frozen adapter. Match every loaded adapter tensor to
the authenticated file after the declared conversion and demonstrate actual
nonzero adapter contribution. Omitting the checkpoint can create a new
LoRA adapter that still generates text.

Use invented same-size, different non-musical images. Verify the actual
non-thinking prompt, empty initial carry and header, image placeholders,
pixel tensors, grid, visual response, finite logits, cached continuation
and bounded native generation with decoding. Check repeatability for an
identical fresh request. Require one greedy beam, one returned sequence,
no sampling or answer-based selection. Taking the first surviving beam
after rejecting another is not equivalent. Preserve the W8 measure and
system limits and lookahead; a shorter non-panel probe tests plumbing
only. Do not infer full-system timing, transcription accuracy, an improved
search policy or equivalence to the historical GPU run.

### Stop at the readiness decision

Except for the isolated fetch above, run offline. Use fresh private
outputs and scratch outside worktrees, read-only inputs and tools, bounded
resources, isolated workers, progress records and a 300-second deadline per
worker. Kill and reap the tree on timeout. Confirm cleanup and recheck
bindings and terminal records before accepting a stage. Stop on a failed
control, unmet prerequisite, tool error or uncertain safety, rights,
integrity, isolation or cleanup. Retain the first failure and unchecked
steps. No automatic retry. Isolate incomplete outputs. Keep all evidence,
results and failures private, including aggregates. Public discussion
covers only method and authority.

Require independent review of readiness and the accepted
[comparison procedure](#read-both-printed-versions) before opening the
panel. No other music, detector work, scoring, training, `TEST`, GPU,
cloud, paid work or uploads here.
Do not change the default reader or any prior result.

## Read both printed versions

For [#2283](https://github.com/hcoona/three/issues/2283), does the
[preselected reader](#identify-one-reader-not-a-family-of-models) follow
the printed edit **and** get both versions right? Require a specific active
[Wave](../../../../../docs/delivery-wave.md) and independent review and
acceptance of the scope and protocol on `main` before private access or
execution. This is one comparison, not one per backend. Local development
and invented checks follow [standing authority](../../../../../docs/governance/record-system.md#work-authorization-and-concurrency).

Choose the backend before opening the panel. Never switch after seeing
a response or restart the comparison on another device. Reuse verified
evidence for unchanged inputs and assumptions; review the affected checks
when they change. A short native control does not establish capacity for
a full system or accuracy.

- **Offline local CPU:** Require independently verified
  [CPU readiness](#check-cpu-readiness-without-opening-the-piano-exercises).
  No credentials, network, installation or new downloads.
- **Private Azure ML inference:** Require the
  [private inference exception](requirements.md#additional-w9c-development-backends)
  and all [serverless safeguards](#w9c-development-backends), including
  cost reservation before staging. Before any transfer, document owner
  approval and rights for the exact adapter, its training sources as they
  affect that use, the strips, destination and purpose. Keep source checks,
  keys, answers, pairings, scoring and review local. Only verified runtime
  and reader dependencies, minimal code, the adapter and anonymous K strips may go
  to the job. Retrieve sealed blind outputs privately. Require independent
  verification of identity and isolation before loading, then of the
  actual GPU path before panel use. Apply the same non-panel input,
  adapter, repeatability, cache and decoding checks. Pin precision and
  kernels in the reviewed plan. CPU readiness does not transfer.

### Fix the population and separate the roles

- Bind the accepted source, tools, method, reviewed readiness decision,
  asset and software identities, receipt digests, controls, order and
  overall deadline privately before accessing the panel. Verify both
  [sealed exercise](synthetic-protocol.md#offline-piano-exercise-check)
  and [known-position](synthetic-protocol.md#compare-original-and-resampled-inputs-at-known-positions)
  provenance. Require exactly the original 60 editions, 180 ordered
  positions and 120 directed single-edit pairs across the four families.
  Do not redraw, redetect, resample, repair or select editions.
- Use the three full-width original-size grayscale **K** strips of each
  edition, with their recorded regions, dimensions, file and decoded
  pixel digests and ordered page reconstruction. Use the verified native
  image preparation, not the resized comparison view. Preserve all original
  holds. The primary stratum requires both sides to have passed the original
  print and K evidence checks. Keep a separate table for all other pairs.
  Do not use model behavior to change either population.
- A trusted controller checks identities and assigns an outcome-independent
  order. Keep the mapping, pair direction, prior decisions and references
  outside the reader. Use a fresh isolated worker per edition, serially.
  Give it only the verified runtime, approved code and frozen model, and
  that edition's anonymized strips in order. No case labels, filenames
  identifying source conditions, answer lengths, reference header, carry,
  draft, feedback, other edition or prior outputs. Do not open answer
  content for scoring until the complete blind record has been sealed.

### Preserve the actual first choice

1. Recheck the reviewed inputs, method, safety, isolation and runtime.
   Require independent pre-load verification bound to the comparison code
   and controls. Use FP32 on CPU. Keep the verified frozen adapter,
   processor and non-thinking template on either backend. Recheck all
   loaded parameters as in readiness.
   Begin every edition with empty header and carry. At each position start
   a fresh generation cache; only the preceding accepted first reading
   of this edition may supply state and open-measure budget. Use the
   [blind prompt and prefix rules](../src/sheet_music_omr/training/decoding.py)
   with the supplied page and system numbers.
2. Commit each attempt before generation. Bind the actual prompt, decoded
   pixels, token IDs, masks, pixel tensors, image grid and placeholders
   to that position. Check the inputs passed to native generation,
   visual participation, finite logits and actual cache continuation.
   Record equal, different and unobserved processor image inputs across
   each edit separately from text context. A different tensor does not
   identify which mark caused it. Original-size intake does not imply that
   the native processor preserves every pixel.
3. Use the [native Arm A generator](../src/sheet_music_omr/training/slice_b_worker.py)
   once: one greedy beam, one return, no sampling. Keep the W8 limits
   of 768 tokens per measure and 3,072 per system, including incoming
   measure consumption and the existing four-token lookahead, never extra
   answer capacity. Seal the generated continuation and termination
   evidence before checking its decoded text. Retain the native final
   newline rule. Require a complete, uncapped, unmarked valid system and
   a valid assembly prefix. No alternate beam, manual correction, salvage,
   inferred repair, truncation to a valid prefix or restart after a gap.
4. Keep malformed, capped, rejected or review-requiring responses as
   unsuccessful readings. Record later dependent positions as not attempted.
   Record exactly one terminal status per position. Freeze all versions,
   first choices, acceptance decisions and gaps before revealing references.
   Reconcile the sealed records independently; reject missing, duplicated,
   reordered, replaced or unbound results, not just count discrepancies.

### Judge each side against its own print

Only after the freeze, verify the corresponding sealed Text Score 2
references and their system-to-score assembly, clock and directed edits.
Require the original system and measure spans, including both staves, for
member comparison. Do not realign a wrong bar to maximize matches.

- **Whole reading:** Require complete successful assembly on that grid.
  Compare the full written score, including headings, meter, barlines,
  durations, pitch spelling, stems, chord membership and relationship
  endpoints. Allow one consistent voice renaming per staff across the
  whole score and a consistent renaming of tie labels, not reassignment
  of members or a fresh mapping per bar. Retain the stricter canonical
  text comparison separately. A missing or unusable system cannot pass.
- **Local edit:** Compare the affected staff in the edited measures,
  including absence, simultaneous voices, repeated attacks versus
  continuation, and both ends and direction of a tie. Bind members by
  measure, staff, displayed staff, exact onset, duration, spelling and
  multiplicity. An open endpoint, a changed pitch, or a missing note
  cannot stand in for a correct continuation. Distinguish unavailable
  comparisons from confirmed mismatches. Report valid prefix and exact
  system matches separately; they cannot establish a complete reading.
- **Protection:** Compare unaffected material at fixed addresses, including
  neighboring measures, the other staff, shared-stem chords and unchanged
  ties or repeated attacks. Record correct-to-wrong and wrong-to-correct
  changes separately, as well as losses of support. Do not count a gap
  or ambiguous pairing as preserved. A reader may get the changed upper
  tie right and wrongly tie a repeated lower member. The local edit can
  pass while the protection and complete reading fail.

For each family and stratum, keep both side decisions and joint counts
over **all** its pairs. Report first-choice changes separately from local
and whole paired successes. Only two correct sides pass; a constant guess
or the two correct answers exchanged cannot pass. Keep unknowns and
failures in the denominators. Independently recount from the sealed facts.
Pairs reuse editions; these are not independent works or evidence of a
learning gain, automatic localization or real-world transfer.

### Bound the comparison and stop

Before opening the panel, run invented positive and refusal controls for
the input and reference bindings, changed processor input, blind boundary,
cache, first choice, gap, whole assembly, edit direction, protected member,
counting, timeout and cleanup. Bind unchanged controls only where their
assumptions still hold. Preserve isolation. Before access, justify and
freeze resource bounds from the workload, observed peaks and available
capacity, including host and process limits and safety margins. A virtual
address ceiling is not a resident memory requirement. Monitor actual usage
and headroom; stop if protection cannot be maintained. A preflight refusal
does not consume a reading. After resolving the cause, recheck within
scope without a new grant. Do not relax safeguards to pass a failed check.

On either backend, supervise initialization before reading
pixels (252 seconds), each system from intake through decision (300 seconds
each) and final verification and exit (120 seconds) independently, without
borrowing time. Limit the edition worker to 1,272 seconds in total. Record
progress and enforce the predeclared overall cutoff. Limit auxiliary
workers to 300 seconds each. On Spot also enforce the shorter applicable
worker, reservation and job deadlines.

Use read-only inputs, credential-free reading workers and fresh private
outputs outside worktrees. No automatic retries or rereading. Distinguish
a normal decoder refusal from a tool or supervision failure. On the latter,
a timeout, a failed control or uncertain provenance, isolation, integrity
or cleanup, stop the comparison, kill and reap the tree, preserve the first
failure and unchecked positions and do not score a partial run. No new
acquisition, training, detector work, other music, `TEST`, changes to
prior records or external effects outside the selected route. Independently
review the local disposition. All evidence, failures and results including aggregates
remain private; public discussion covers only method and authorization.

## Train on matched piano practice

For [#2283](https://github.com/hcoona/three/issues/2283), improve the
first reading of **what this edition prints**, without a draft. Use
[original piano pieces](synthetic-protocol.md#compose-the-training-and-reading-sets)
to teach and test distinctions that musical convention alone cannot settle.
For example, an added voice changes the answer. A scan of the same
notation does not. Keep the [engine and scan comparisons](#w9c-matched-data-comparisons)
separate.

### What can vary between experiments

For new offline CPU practice comparisons, the
[Wave](../../../../../docs/delivery-wave.md#improve-draft-free-piano-transcription-with-synthetic-training)
bounds the work and its effects. This protocol and the
[backend rules](#w9c-development-backends) govern a **class of experiments**.
Within them the investigator chooses the notation question, musical
backgrounds, contrasts, sample sizes, seeds and matched practice schedule.
These are run parameters, not new grants. No owner approval, Wave edit or
protocol PR is needed for each choice, stage or run. Repository changes
and evidence reviews still follow the [repository rules](../../../../../docs/governance/record-system.md#work-authorization-and-concurrency).

Before generating research material, freeze the
[decision and counterexample](recognition-design.md#how-to-choose-the-next-experiment)
in the private run record. Fix both sets of authors and rules, assignments,
coverage, holds, order, one intervention, matched budget, reader, outcomes,
minimum useful gain, support by work and family, protections and stops.
Bind the implementation, environment and time window. Verify capacity for
the complete comparison, including checks and cleanup, within applicable
limits. Record actual costs and failures. Check changed assumptions on
invented positive and negative cases before relying on them.

Keep the [training controls](#choose-the-training-path) and
[blind comparison](#decide-from-new-readings) below. Require complete
primary readings and correct readings across the contrast, not just a
local improvement. Count repairs on already comparable grids separately
from recovered coverage. Protect ordinary works, unaffected voices and
cross-system relations. Keep every result, failure and aggregate private.
Previous works, including holds, are for exclusion only. Do not reuse
earlier readers, reopen stopped comparisons, reset deadlines or renew
exceptions. Changing a seed or renaming a run cannot override a stop.

A different evidence standard or an unsupported method needs review
and acceptance of the affected protocol before use. A new stage, input
source or effect outside the grant needs prior Wave coverage. Pause only
the affected work.

### Correct a preparation error

For these new comparisons, distinguish a **failed preparation attempt**
from a terminal study stop. A verified tool defect during offline
preparation can be corrected within the same study, before the zero-update
diagnostic, fitting or generation of reading works. For example, a
validator might require a trailing space that the template removes from
an empty final field. Prove the false rejection on invented inputs and
still reject a missing field. Do not change the prompt or weaken the
check to admit a row.

First stop and reap the failed attempt, retain its first failure and costs,
and verify that no later stage started. Isolate its outputs. Bind and
review the correction against the original contract. Repeat the full
affected check in a fresh private directory from verified, unchanged
inputs. Keep the original freeze, exclusions, deadlines and charges.
Never retry automatically. A different print, replacement work, changed
supervision or threshold is not a tool repair.

Stop on insufficient support or time, uncertain history, provenance,
integrity, isolation or cleanup, leakage, or a failed learning or reading
control. Never override an explicit stop. This correction rule applies
only to new, local CPU comparisons on original synthetic music, not
earlier studies, paid work or access to private source collections.

### Choose the training path

Use the [W9c backends](#w9c-development-backends) under the active
[Wave](../../../../../docs/delivery-wave.md). The [general practice scope](#what-can-vary-between-experiments)
is for the offline local CPU only. It does not add workloads to Azure.
The original comparison of ordinary practice with second-voice exercises
retains its existing backend options. Use the designated Serverless A100
Spot route only for an already covered workload under its own protocol
and original isolation, cost, reservation and cleanup conditions.
Choose before fitting and use the same backend for both arms. No new
budget, download, real data, real-adapted weights or `TEST`. Keep sources,
rendering, reference checking, role assignment and scoring local. Apply
the [exercise checks](synthetic-protocol.md#compose-the-training-and-reading-sets)
instead of W9c corpus intake.

Use accepted records for facts they establish. A reliable record of a
previous run is evidence of that run; it does not require another execution.
Check the identities actually consumed, changed dependencies and claims
not covered. For example, a known segmentation omission justifies using
complete single-system pages here. It does not establish that a new
target contributes to training. Do not rerun the frozen reader or reopen
a stopped comparison to qualify these arms.

1. Use the pinned cached Qwen3.5-2B base, native non-thinking processor
   and a fresh LoRA initialization. No previous adapter, optimizer or
   schedule. Freeze the source, recipe, exact training order, device,
   resource limits, seeds, final checkpoint rule and decision criteria
   privately before fitting. Bind both arms to identical starting tensors,
   work exposure, slot count, optimizer, accumulation and update count.
   Change only the designated versions. Report actual tokens and compute.
2. Verify each slot with the [native training path](../src/sheet_music_omr/training/models.py):
   original image, processed tensors, prompt and assistant boundary,
   target IDs, loss positions and allowed logits. Use the Verovio masks
   and keep the required initial clefs. Check that the added voice and
   both tie ends receive supervision. For shared slots require identical
   inputs and targets. A skipped row in a two-row update is not a matched
   update even if the other row supplies nonzero gradients.
3. Complete the [same-path zero-update diagnostic](#what-a-comparison-establishes)
   for the chosen training path on a fixed eligible fitting row. Keep
   that result separate from fitting. Require checkpoint save and reload
   agreement. Use separate, fresh optimizer states and train to the
   fixed final step, not the best result on the reading set. Stop for
   invalid loss, gradients, skipped slots, input drift or broken isolation.
   Bound each training run by 28,800 seconds, require progress within
   300 seconds per system or step and respect any shorter deadline.
   Apply W9 process cleanup, private output and immutable run records.

### Decide from new readings

Give both locked readers the same complete pages, in order within each
piece. Use one greedy return per system, native W8 token limits and
lookahead, no draft, reference boxes, answer hints, sampling, salvage
or second choices. Only earlier accepted predictions of that reader
on that version can supply state. Keep gaps and failures. Seal both sets
of first choices before revealing answers. A missing arm means no comparison.

- Count each primary work once. Require all systems, valid unmarked
  assembly, agreement with the printed measure grid and complete canonical
  Text Score 2 content. Report raw paired wins and losses, ties, coverage
  and the difference in fractions correct. Keep both-correct edit pairs
  and any teacher-forced diagnostics separate. Neither can rescue a miss.
- Check real reattacks, continuations, chord members, the opposite staff
  and cross-system endpoints at fixed addresses. Report new and repaired
  errors separately, with lost support and unknowns. Use control-correct
  positions as the denominator for harm, not all printed positions.
  Independently recount and report sensitivity to removing a work or family.
- Before fitting, fix the minimum useful difference, support and harm
  bounds. Without sufficient evidence report feasibility only. Interpret
  the finite set and fixed seed, not a population or real-world effect.
  Retain failures and discrepancies. Require independent evidence review.
  Keep results private, including aggregates. No automatic promotion,
  deployment or real-page evaluation follows.

## Specific piano practice designs

These designs preserve the comparisons and exceptions they describe.
They are not prerequisites or continuing permission to run them.
For new work start with [matched practice](#train-on-matched-piano-practice).

### Check ordinary piano reading after training

For [#2283](https://github.com/hcoona/three/issues/2283), retain the locked
final ordinary and enhanced practice readers for a separate exploratory
comparison on [new pieces](synthetic-protocol.md#write-new-pieces-for-a-follow-up).
Use the offline [local CPU](#w9c-development-backends) only. Bind the cached
base, both synthetic adapters, processor, code, limits and prior evidence.
No fitting, model selection, reuse of old questions for inference or
change to any earlier decision. The question is whether the enhanced
reader preserves ordinary notation the control reads correctly. A second
question is whether emphasizing the page helps during generation, rather
than just when the correct prefix is supplied.

1. Before generating the set, fix the sample design, qualification rules,
   minimum useful gain, required support per class and family, harm bounds,
   first-choice policies, diagnostics and stopping rules. Use the same
   [blind first reading](#decide-from-new-readings) and whole-work criteria
   as above. Compare the two readers under the same native greedy rule.
   Score ordinary works separately from the second-voice check.
2. Separately compare the enhanced reader with and without
   [visual contrast](../src/sheet_music_omr/training/visual_contrast.py).
   Keep the same batch geometry. At every step use the true page and a
   white page of the same size, the same prompt, positions, allowed tokens
   and that policy's own generated prefix. Keep visual states separate.
   For page score `p` and white score `w`, retain legal tokens within two
   logit units of the page maximum and maximize `p + 0.5 * (p - w)` in
   FP32. For example, scores `(5, 4)` against `(5, 0)` change the choice
   from the first token to the second. Never promote a distant or masked
   alternative. Take the first maximum in token ID order. Advance both
   contexts with that one choice. The control uses the page maximum alone.
   Preserve native limits, forced stops and rejection. Check synchronized
   histories, neutral controls and mask parity on non-study examples first.
   Stop on drift, incompatible masks, nonfinite legal scores or an empty
   choice. The white page is not another reading or a test of one glyph.
3. Seal all planned first choices before revealing answers. Retain the
   failed stage and unfinished work on interruption. No selective retries.
   Count a comparison only with both arms complete. Report the paired
   work outcomes and sensitivity above, first differences, downstream
   differences, blocked pages and actual cost. For each protection class
   show reference, comparable and control-correct counts, repairs, new
   errors and support lost from correct positions. Count that loss as
   possible harm, not retention. Repairs do not cancel harm.
4. Only after sealing, test sensitivity to an earlier wrong pitch by
   comparing next-token choices at fixed later positions with and without
   a single substitution in a supplied correct history. Keep the image,
   positions and remaining history fixed. Report unsupported cases.
   Neither these conditional choices nor co-occurring errors establish
   propagation in the autonomous reading. Retain the independent recount,
   review, private custody and limits on conclusions above.

### Learn the written octave

For [#2283](https://github.com/hcoona/three/issues/2283), can a different
allocation of pitches in the same practice budget improve autonomous
first readings without harming lower notes? Use the offline
[local CPU](#w9c-development-backends) with the same synthetic piano
inputs and cached base. This is a **new comparison**. It does not
change the pre-fit freeze or the decisions of either earlier study.

Use the locked final second-voice practice reader as the control. This
narrow exception to the historical-arm restriction above applies only
to that fully recorded synthetic fit, not to a real-adapted reader or
an earlier evaluation. Trust matching training records instead of
repeating that fit. Train the challenger from the same fresh initialization,
**not** from the control checkpoint. Never use a prior reading piece
for training, selection or another inference.

1. Before training, freeze the [octave practice and reading design](synthetic-protocol.md#pair-written-octaves),
   generator identities, work groups, holds, order, scoring, minimum
   useful gain, support, harm limits, resource bounds and stop rules.
   Verify the control's base and initial adapter tensors, recipe, actual
   exposure, loss positions and final checkpoint from retained records.
   Require the same processor, training implementation, numerical path,
   starting tensors, optimizer and schedule, work and page slots, order,
   supervised token budget and updates. Record environment differences.
   Stop the matched study if equivalence on these inputs is not established.
2. Apply the [training checks](#choose-the-training-path), including the
   same-path zero-update check on an eligible changed slot, actual pixel
   and loss checks, fixed last step and reload. Verify the octave digits
   themselves are supervised. A pitch in a header, a masked target or
   an unused page is not an exposure. Bind both locked readers before
   generating the new reading set.
3. Follow the [blind first-reading rules](#decide-from-new-readings) with
   identical native greedy decoding and no visual contrast. Seal both
   full batches before scoring. Count the high edition once per paired
   work as primary, and report both editions correct, low-edition
   regressions, missing or unsupported positions and all unchanged
   controls separately. Always writing the high octave could win on the
   primary edition while losing every low one. Require improvement in
   **both** the primary and paired whole-work measures. Neither local
   pitch accuracy nor gains from recovering output alone suffice.
4. Check control-correct addresses on both editions and on separate
   protection pieces. Report upward and downward substitutions, repairs,
   harms and lost support, including chord members, other staff, second
   voices, real reattacks and both ends of cross-system ties. Set support
   and harm bounds by class before fitting. Count lost support from
   previously correct positions as possible harm, not retention. Repairs
   cannot offset harm. Require independent recount, work and family
   sensitivity, measured cost and
   independent evidence review. Keep failures and rejected work. Do not
   retry a reading or select a checkpoint by its answers. No pooling
   with previous results, default change, publication or real-page claim.
   This tests a finite change of practice, not a unique error mechanism.

### Vary the print across practice passes

For [#2283](https://github.com/hcoona/three/issues/2283), compare repeating
one version of each work with practicing [all four versions](synthetic-protocol.md#cross-chord-and-rhythm-edits)
of it. Can the reader follow both the upper note of a chord and a separate
change of rhythm on new music? This is a new offline [local CPU](#w9c-development-backends)
study. Keep earlier decisions and all original checks in force.

1. Use the [matched training path](#choose-the-training-path) for **two new
   fits**. Use the same fresh starting tensors, optimizer, seeds, processor,
   numerical path and final step. Keep the order of works and pages, number
   of updates and total supervised tokens per pass equal. Freeze the design,
   independent generators, groups, eligibility, ordering and primary-version
   rules, support, scoring, useful gain, protection and resource bounds
   before training. Verify actual images, targets, loss positions, changed
   members, durations, ties and reattacks. Confirm each visit in the
   optimizer record. Stop on an unverified match. Report distinct inputs,
   exposures and measured cost.
2. For context only, also bind the recorded final **synthetic** challenger
   from [written-octave practice](#learn-the-written-octave). Verify its
   identity, history and reload from existing records. Do not repeat that
   fit or initialize either new fit from it. This exception permits only
   a separate first reading on the same new works. Its training budget and
   material need not match. A gain over this reference cannot establish
   an effect of rotating the versions.
3. Lock all three readers before generating the new pieces. Apply the
   frozen rules after generation and holds. Bind the retained versions,
   primary assignments, answers and order before inference. Use the same
   [blind first-reading rules](#decide-from-new-readings), native greedy
   choice and anonymous order for all three. No visual contrast, teacher
   forcing, repair, retries or selection by results. Seal all three batches
   before revealing answers. Retain failures and blocked pages. Stop the
   comparison if a batch is incomplete.
4. Compare rotation with repetition. Require useful gains on both the
   primary whole works and the number of works read correctly in **all
   four** versions, including corrections of content on an existing grid.
   Report both ends correct for each single edit with the other factor
   fixed. Keep local chord and rhythm checks separate from whole works.
   Report paired gains, regressions and sensitivity to each work and family.
   Give both comparisons with the earlier reference separately. Do not pool
   results or pick a different challenger after reading.
5. For every version and the separate protection pieces, check previously
   correct content and lost support as in the [octave study](#learn-the-written-octave).
   Include both chord members, written octaves outside the edit, durations,
   real attacks, the other staff, second voices and both ends of ties.
   Missing evidence is not retention. Repairs cannot cancel new harm.
   Require the prespecified support and protection checks against **both**
   repetition and the earlier reference for a positive recommendation.
   Keep the independent recount, evidence review, private custody and
   limits on conclusions. No new data source, default change, real-page
   evaluation or publication.

### Recheck one printing before fitting

For [#2283](https://github.com/hcoona/three/issues/2283), the owner approved
one exception to the prohibition on reopening stopped comparisons. It
covers **only** the mixed-meter [practice rotation](#vary-the-print-across-practice-passes)
design stopped before either fit or the generation of reading works.
It does not reopen the earlier duple-only design. Preserve both stops.

Require independent review and acceptance on `main` before using the
[one spacing revision](synthetic-protocol.md#one-spacing-revision).
Verify the original private freeze, the stops, the unstarted stages and
the remaining time. In a new private root record exclusive consumption
of the exception **before** re-engraving. A missing or ambiguous history
cannot authorize an attempt. Interruption, failure or completion consumes
the exception. No second setting, partial retry or substitute work.

Only if the revised print meets the original support and verification
requirements may the two unstarted fits and three first readings proceed.
Keep the original order rules, matching, independent checks, scoring,
protection, resource ceilings and absolute deadline. Do not reset costs
or clocks. Stop on insufficient time, evidence or support. No new
backend, budget, input source, access or publication.

### Learn a chord and its incoming tie together

For [#2283](https://github.com/hcoona/three/issues/2283), test whether
practicing [all combinations of three cues](synthetic-protocol.md#cross-three-cues-at-a-chord)
helps a reader distinguish chord members, written durations and attacks
on new music. This is a new local CPU comparison under the existing
[backend limits](#w9c-development-backends). Do not reopen a previous
study or use historical fits, questions or predictions as training or
evaluation data. Use prior sources only for exclusion.

1. Follow the [matched path](#choose-the-training-path) with two new
   fits. Repeat each work's assigned version in both arms, without
   rotation. Use the same works, page order, passes, fresh initial
   tensors, optimizer, updates, supervised token totals per pass and
   final-step rule. Freeze the private design, independent generators,
   eligibility, order and primary rules, coverage, scoring, required
   gains and protections, resource estimates and cutoff before fitting.
   Verify actual processor inputs and loss positions, including both
   heads, written values and both ends of a tie. Check the changed
   training slots, unchanged slots and every realized update. Keep the
   same-path zero-update check, reload checks and failure rules.
2. Lock both readers before generating any new reading works. Apply the
   frozen holds, verify remaining support and bind the actual versions,
   answers, page identities and order before inference. Follow the
   [blind first-reading rules](#decide-from-new-readings) and seal both
   full batches before revealing answers. No rereading or partial scores.
3. Require useful gains in complete primary works and in works correct
   across the entire four-version set. Require actual content corrections
   on previously comparable grids, not just recovery of usable output.
   Also freeze the required support and useful paired gain in works
   with the target jointly correct in all four versions: both members,
   written values, attacks and directed tie endpoints. Require that
   gain to claim better joint recognition. Fixing only unrelated notes
   cannot establish it. Count both ends correct for each edit. Separate
   the combinations covered by the control from those it omits.
   Report attainable gain,
   raw gains and losses, local errors, lost support, work and family
   sensitivity and measured cost. If the control leaves too little room
   to pass, report that limit; do not infer equivalence or change the test.
4. Apply the [written-octave protection rules](#learn-the-written-octave)
   to each version role and the independent protection works. Include
   both members, timing, the following note, the other staff, second
   voices, attacks and directed endpoints with and without ties. Missing
   evidence is not retention. No offsetting harm with repairs. Require
   independent recount and evidence review. Results stay private. No
   promotion, real-page inference, new acquisition or deployment.

### Read a tie into the upper member

For [#2283](https://github.com/hcoona/three/issues/2283), ask a different
post-fit question. When the preceding note matches the **upper** member
instead of the lower one, do the two readers follow the printed connection?
The [joint practice](#learn-a-chord-and-its-incoming-tie-together) contrast
always anticipates the lower member. Counting one tie or one new attack
cannot tell which note to play.

Use only the two recorded, locked final synthetic fits from that study.
This narrow exception permits their use on the [new member-transfer set](synthetic-protocol.md#switch-the-anticipated-member),
not another fit, continuation of an earlier comparison or replacement of
held works. Verify successful training, exposure, per-step receipts, reload,
base, adapter and implementation identities. Trust applicable records.
Do not reuse earlier reading works except for exclusion. Preserve all
earlier decisions, stops, costs and time limits.

1. Use the [offline local CPU](#w9c-development-backends). Before generating
   any works, freeze the new independent authors and design, coverage and
   exclusion rules, primary assignment, order, evidence, scoring, useful
   differences, protection by role, workload estimates and stops. Verify
   remaining time. After holds, check attainable support and bind all
   retained pages, answers and order before reading.
2. Keep the [blind first-reading rules](#decide-from-new-readings), both
   complete seals before reveal, and all joint practice safeguards. Require
   useful paired gains on primary and four-version complete works and on
   joint recognition at the target across all four versions. Include
   corrections on existing grids. Separately require improved assignment
   of the upper continuation and lower attack against the no-tie mate:
   fixing unrelated notes, durations alone or invalid output alone cannot
   establish this transfer. Check the lower-member comparison and all edit
   pairs. Report opportunity, losses and missing support independently.
3. Require the original protection checks for every role and for separate
   protection works, including both members, the preceding and following
   notes, second voices and both sides of a break. Keep independent
   recount, work and family sensitivity and evidence review. No results
   if the panel or either reading is incomplete. No pooling, selection,
   publication, deployment or inference about real pages.

### Practice both members in the same music

For [#2283](https://github.com/hcoona/three/issues/2283), test whether
separating the anticipated pitch from the presence of a tie **within each
work** helps a new reader. This is a new matched comparison, not another
panel for earlier readers. Use the [matched practice path](#choose-the-training-path)
on the offline local CPU and [new music](synthetic-protocol.md#cross-member-and-tie-within-a-work)
in both arms. Keep all earlier stops, costs and limits. No prior weights,
practice or reading works as inputs to learning or evaluation. Use prior
music only for exclusion.

1. Freeze both sets of independent authors, the background variation and
   hold rules, group assignments, schedules, minimum useful differences,
   support by role and family, protection and stopping rules **before**
   generating research material. Verify a private absolute time limit and
   remaining capacity for both full paths. Stop on insufficient support or
   time; do not redraw, extend the deadline or reduce the planned workload
   to get a result.
2. Use two fresh fits from identical initial tensors. Each sees the same
   works in the same page slots over four passes. The control pairs each
   member with one tie state per work, twice. The alternative practices
   all four member-by-tie combinations once per work. Match the first two
   passes. In the last two change only the anticipated member and, when
   tied, its connection. Keep the tie state in every slot. Across a block
   of four works with the same dyad, duration and page count, require all
   four combinations in **each** arm on every pass. Hold the entire block
   on any exclusion.
3. Apply the [joint practice safeguards](#learn-a-chord-and-its-incoming-tie-together)
   for training, not its different assignment rule. Match supervised
   token totals by pass and actual update schedules. Check the individual
   heads, attacks, written times and both tie endpoints in the actual
   training labels and loss positions. Verify expected changes to page
   inputs, targets and carry, unchanged slots, all step receipts and
   reloads. Lock both final readers before generating any reading work.
4. Use the [blind first-reading rules](#decide-from-new-readings) on the
   same independently qualified pages. Require useful paired gains in
   complete primary works, complete five-version groups and joint target
   correctness across all five, including corrections on existing grids.
   Separately require gains on **both** members' tied and untied pairs,
   with ties repaired on the same works as the new pair successes.
   Require common grid and pitch support; a duration fix alone cannot
   prove better attachment. Check all edit edges, including actual tied
   switches within and across pages. Keep all joint practice protections
   for every role and independent protection works. Recount independently
   and check work and family sensitivity. No partial scores, pooling,
   selection, deployment or inference about real pages. All results and
   failures, including aggregates, remain private.

## W9c development backends

For [#2283](https://github.com/hcoona/three/issues/2283), require the
[additional backend requirement](requirements.md#additional-w9c-development-backends),
this protocol, the [paired qualification](synthetic-protocol.md#w9c-paired-score-and-image-qualification)
for corpus contrasts or [exercise qualification](synthetic-protocol.md#compose-the-training-and-reading-sets)
for original practice, and an active [Wave](../../../../../docs/delivery-wave.md) covering
this extension, independently reviewed and accepted on `main` before use.
This is not a launch instruction. It does not extend the pilot, reopen
[stopped comparisons](https://github.com/hcoona/three/issues/686#issuecomment-7979661162)
or authorize restoration, installation or acquisition. Keep the original
local RTX 4090 route available on its existing terms.

### What may run where

- **Local CPU.** The owner-designated local development host may run
  preparation, diagnostics, fitting and evaluation offline. Require the
  existing W9 input, ledger, tool, timeout, isolation and cleanup checks.
  Keep private inputs read-only and `TRAIN_DEV` fold-isolated. Verify the
  actual CPU environment instead of requiring the original GPU environment
  or CUDA dispatch. Do not install missing dependencies under this grant.
  This does not authorize paid cloud CPU jobs or a different local GPU.
- **Azure Machine Learning.** Only synthetic diagnostics, fitting and
  synthetic evaluation with the pinned `Qwen3.5-2B`, plus the no-data
  check below. The sole exception is the separately authorized
  [paired first reading](#read-both-printed-versions): its sealed exercise
  checks replace W9c corpus qualification for those strips only. Keep
  all other real-adapted weights, source admission, rendering, private
  repertoire, historical ledgers, mappings, drafts, real-page evaluation
  and calibration local. No `TEST` data or derived material,
  archive mounts or transfers between account domains. Use the existing
  designated personal OMR workspace and its job storage, not a team
  workspace or the owner's recovery container. No workspace, network,
  quota, identity, permission or persistent compute changes.

The following rules replace the original workstation, environment and
network assumptions **only for the specified steps**. Enforce W9 controls
locally before issuing any job; for a workload send a digest-bound input
manifest, not private paths or the control ledgers. Retain the W9
development limits, including the shorter of the applicable worker deadline
and the reserved window. A result from a new backend is not a replacement W8 anchor.

### Before any Azure job

1. Bind the exact tenant, subscription, workspace, region, storage target,
   Entra user and client versions privately against the owner's current
   infrastructure records. Use the existing silent user session and job
   user identity. Check service access, SKU and quota, storage and egress
   controls, pricing, other active jobs and prior liabilities. No secrets,
   account keys, signed URLs or login state in command arguments, bundles,
   reports or logs. Keep identifiers and service receipts private. Stop
   rather than change access or accept a different destination.
2. Use one durable private append-only reservation history outside worktrees
   for this extension across machines and sessions. Confirm exclusive
   controller ownership and continuity, including any earlier attempts;
   never initialize from a stale copy. Before the first billable effect
   (including any staging), atomically check and durably reserve the entire
   attempt against **both** Wave ceilings. Count allocated GPU time, not
   utilization or successful steps. Round bounds up to integer microdollars
   and GPU-seconds. Include queue-related charges, startup, image pulls,
   storage through confirmed expiry, transfers, logging, preemption, all
   provider attempts, cancellation latency and cleanup. Keep a finite queue
   deadline and independently enforced job timeout. Verify a conservative upper
   bound for the whole lifecycle, including service-side behavior. If any
   cost, rate ceiling, duration, retention or enforcement is unknown, do
   not stage or submit. [Budget alerts](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-acm-create-budgets)
   and a worker timer alone do not establish such a bound.
3. Charge each reservation permanently, including failed and partial
   attempts. Track actuals separately. Refuse a reservation exceeding
   either remaining balance, or new work after reaching either ceiling.
   For example, enough money but only 600 GPU-seconds left cannot admit
   even a 900-second allocation. Do not spend pending refunds. Bind an
   immutable attempt ID, input and job digests, reservation, operation
   deadlines and cleanup owner before external mutation. A restart must
   recover that state, not allocate a fresh ID to an ambiguous submission.
4. Before a live attempt require offline application-boundary checks of the
   actual controller against the [reservation model](models/SpotReservations.tla):
   exact fit, each ceiling alone exceeded, duplicate or competing requests,
   a lost reply, crash after reservation, cancellation, partial output and
   late billing. Require no submission on a failed guard. Check that a
   mutated admission decision is detected. A missing or incomplete trace is
   unresolved, not a pass. The model assumes atomic reservations, accurate
   bounds and trustworthy settlement. It cannot prove those premises or
   guarantee service availability. It models at most three attempts in
   abstract units. In separate temporary configurations change `Policy` to
   `costOnly`, `timeOnly` or `retryUnknown`; each must break an invariant.
   `NoExactFit` under `both` must also fail.

    ```shell
    mise run tla:tlc -- -workers 1 -config src/private/app/sheet-music-omr/docs/models/SpotReservations.cfg src/private/app/sheet-music-omr/docs/models/SpotReservations.tla
    ```

### Dispatch and recovery

1. Pin and inspect the resolved [serverless command job](https://learn.microsoft.com/azure/machine-learning/how-to-use-serverless-compute?view=azureml-api-2#configure-properties-for-command-jobs).
   Specify one [Standard_NC24ads_A100_v4](https://learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/nca100v4-series)
   node with one A100, `queue_settings.job_tier: spot`, no compute cluster,
   no on-demand fallback, sweep or parallel submission. Bind
   [limits.timeout](https://learn.microsoft.com/azure/machine-learning/reference-yaml-job-command?view=azureml-api-2#yaml-syntax)
   in seconds. Verify the current client/service contract against these
   references and the pinned job specification. Stop for independent
   re-review on relevant drift, unbounded requeue or unverifiable tier.
2. First use a separately reserved **no-data** job: reviewed digest-pinned
   image, at most 900 seconds of job runtime, GPU model, memory and driver
   check only. No source bundle, score, model or archive. Reconcile service
   identity, applied specification, actual device, terminal state and cost.
   A pass establishes neither numerical parity nor safe data handling.
3. For a workload, require a per-job allowlist binding each input hash,
   expected output role, size bounds, rights, retention and destination.
   Record output hashes at creation and check them on retrieval. Use only
   minimal reviewed code, a licensed pinned runtime and dependencies,
   verified cached weights and eligible synthetic derivatives. Exclude
   real adaptation except for the [specific inference exception](requirements.md#additional-w9c-development-backends).
   Verify cloud-use rights separately: a local-only exception
   for a runtime library or a permissive underlying work is insufficient.
   Do not copy a worktree, raw corpus or virtual environment.
   Check the effective uploaded inventory, not just ignore lists. Enforce
   private access, read-only inputs and bounded output paths. Verify
   isolation before staging: limit service traffic to approved job control,
   image and data paths, and deny external access from the learning worker.
   An authenticated workspace is not proof of network isolation. Keep
   fitting, monitoring and held-out inputs separate. Check for unexpected
   files, outputs, telemetry or case content in logs. Reject on uncertainty.
4. Keep at most one outstanding attempt, including queued, interrupted,
   unknown, canceling and unreconciled states. Verify target and device again
   on entry, before model loading. Disable automatic application retries.
   On timeout, eviction, owner stop or drift, stop new work, request
   cancellation of this job if necessary and reconcile by its original ID.
   No new attempt until termination, costs and cleanup are verified. Never
   blindly repeat an upload or submit. Record a retry separately and reserve
   it in full. Quarantine partial outputs; resume only from a verified
   atomic checkpoint binding model, optimizer, scheduler, random state,
   consumed slots and next cursor. Otherwise a restart is a new run.
5. Retrieve only declared outputs to a new private directory. Verify
   provenance and integrity before use. Keep sanitized evidence, failures,
   actual charges and residual liabilities in private receipts. Clean only
   this attempt's assets under its reserved cleanup plan; confirm removal
   or bounded expiry, including service-retained copies. If reconciliation
   fails or actuals exceed a bound, block new work and escalate to the
   owner. No automatic promotion, publishing or snapshot writes.

### What a comparison establishes

For model work verify the pinned base, code, fonts where relevant, runtime,
processor, precision, kernels and device on each path. Use a fresh
synthetic fixture for native forward and decoding checks. Before fitting check target and
mask parity, the actual processor input, gradient controls and checkpoint
replay. Record drift and stop on failed controls. No pretraining exposure
claim follows from a new device. Keep both arms of a data contrast on the
same backend with identical settings; log realized exposure and skips.
Compare backends separately. Unavailable results are not zero scores.

Before comparing training paths on an added backend, first run a separate
same-path gradient diagnostic. Lock one eligible synthetic fitting input,
starting tensors, buffers, RNG state and implementation. Make two reset
observations on that same path, no optimizer or updates. Require identical
raw logits and incoming derivatives and complete matching named, finite,
unclipped adapter gradients. Compare the norm of the concatenated difference
to the nonzero first training-path norm **per input**, maximum 3%. Bind
reduction precision and order; report bitwise equality separately. Never
pool examples to pass, subtract noise or relax other numerical checks.
End the diagnostic even on success. It does not verify another path,
identify a faulty layer, establish learning or restart a stopped study.
