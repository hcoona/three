"""Isolated offline W8 flywheel SFT, reward benchmark and DAPO/GRPO worker."""

from __future__ import annotations

import difflib
import hashlib
import json
import math
import os
import random
import shutil
import stat as stat_mod
import sys
import time
from collections import defaultdict
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, cast

import numpy as np

from sheet_music_omr.assembly import (
    AssemblyStatus,
    assemble,
    validate_system_prefix,
)
from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.edition import (
    prune_segment_cut_tails,
    rebase_segment_to_origin,
)
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.model import SystemDocument
from sheet_music_omr.musicxml_forward import (
    ReviewRequiredError,
    to_musicxml_text,
)
from sheet_music_omr.musicxml_reverse import MusicXmlError
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import validate_document
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.training.decoding import (
    _CandidateReader,
    _LengthCapError,
)
from sheet_music_omr.training.models import (
    ArmAFamily,
    TextScore2DomainTokenizer,
    _arm_a_batch,
    _arm_a_messages,
    _manifest_prompt,
    _MeasureBudget,
    _read_crop,
    format_arm_a_chat,
    load_packaged_crop_manifest,
    run_arm_a_manifest_train_step,
    run_arm_b_manifest_train_step,
)
from sheet_music_omr.training.slice_b_worker import (
    _build_arm_b_model,
    _eval_arm_a_val_loss,
    _IncrementalBpeDecoder,
    _interleave_musescore_rows,
    _is_arm_a_prefix_irreversibly_capped,
    _load_arm_a_for_worker,
)
from sheet_music_omr.writer import write_document

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

W8_MAX_MEASURE_TOKENS: Final = 768
W8_MAX_SYSTEM_TOKENS: Final = 3_072
EXPECTED_W6_CROPS_50K_SUMMARY_SHA256: Final = (
    "b0f3cf6ef51973e07c9aa8f4914b14f9d23d9ed392699207c10d8aaa0df2756f"
)
EXPECTED_SYNTH_TRAIN_CROPS_SHA256: Final = (
    "3fbdabca6dde5245638c0f3202c19c8b118221126073d4e9a7d4cfc8d3ffa538"
)
EXPECTED_SYNTH_VAL_CROPS_SHA256: Final = (
    "755e9446db5be5183b0b0db79ccd26dd21784ecc1787c9e7a0e709505e07cf5c"
)


def _check_regular_no_symlink(target: Path, root: Path) -> None:
    cur = target
    while True:
        if cur.is_symlink():
            msg = f"symlink forbidden: {cur.name}"
            raise StopConditionError(msg)
        if cur in {root, cur.parent}:
            break
        cur = cur.parent


def verify_frozen_w6_crops_50k(dataset_dir: Path) -> dict[str, str]:
    """Verify frozen ``w6-crops-50k`` summary and split manifest digests."""
    ds = dataset_dir.absolute()
    _check_regular_no_symlink(ds, Path(ds.anchor))
    checks = {
        "summary_sha256": (
            ds / "summary.json",
            EXPECTED_W6_CROPS_50K_SUMMARY_SHA256,
        ),
        "synth_train_crops_sha256": (
            ds / "synth_train" / "crops.jsonl",
            EXPECTED_SYNTH_TRAIN_CROPS_SHA256,
        ),
        "synth_val_crops_sha256": (
            ds / "synth_val" / "crops.jsonl",
            EXPECTED_SYNTH_VAL_CROPS_SHA256,
        ),
    }
    out: dict[str, str] = {}
    for key, (p, exp) in checks.items():
        _check_regular_no_symlink(p, ds)
        if not p.is_file() or not stat_mod.S_ISREG(p.lstat().st_mode):
            msg = f"missing frozen w6-crops-50k file: {p.name}"
            raise StopConditionError(msg)
        with p.open("rb") as fp:
            got = hashlib.file_digest(fp, "sha256").hexdigest()
        if got != exp:
            msg = f"frozen w6-crops-50k digest mismatch on {p.name}"
            raise StopConditionError(msg)
        out[key] = got
    return out


def compute_two_stage_token_cap_audit(  # noqa: C901, PLR0915
    crops_jsonl_path: Path,
    *,
    qwen_tokenizer_dir: Path | None = None,
    max_measure_tokens: int = W8_MAX_MEASURE_TOKENS,
    max_system_tokens: int = W8_MAX_SYSTEM_TOKENS,
    verify_synth_val_sha256: bool = True,
) -> dict[str, Any]:
    """Replay _MeasureBudget and _CandidateReader on BPE & domain tokens."""
    raw = crops_jsonl_path.read_bytes()
    crops_sha = hashlib.sha256(raw).hexdigest()
    if verify_synth_val_sha256 and crops_sha != EXPECTED_SYNTH_VAL_CROPS_SHA256:
        msg = "synth_val/crops.jsonl SHA-256 mismatch during token-cap audit"
        raise StopConditionError(msg)

    rows = [json.loads(ln) for ln in raw.decode("utf-8").splitlines() if ln]
    by_variant: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_variant[str(r["variant_id"])].append(r)
    for v_rows in by_variant.values():
        v_rows.sort(key=lambda item: int(item["system_index"]))

    dom_tok = TextScore2DomainTokenizer()
    bpe_tok: Any = None
    if qwen_tokenizer_dir is not None:
        tr_mod = import_module("transformers")
        bpe_tok = tr_mod.AutoTokenizer.from_pretrained(
            str(qwen_tokenizer_dir),
            local_files_only=True,
            trust_remote_code=False,
        )

    bpe_cache: dict[int, str] = {}

    def _bpe_pieces_incremental(txt: str) -> list[str]:
        inc = _IncrementalBpeDecoder(bpe_tok, bpe_cache)
        out_p: list[str] = [
            inc.push(int(tid))
            for tid in bpe_tok.encode(txt, add_special_tokens=False)
        ]
        if out_p and (rem := inc.flush_remainder()):
            out_p[-1] += rem
        return out_p

    def _audit_stream(  # noqa: C901
        piece_fn: Any,  # noqa: ANN401
        *,
        reserve_eos_slot: bool = False,
    ) -> dict[str, Any]:
        total = 0
        passed_both = 0
        stage1_fail = 0
        stage2_fail = 0
        max_sys_len = 0
        max_meas_len = 0
        eff_sys_limit = (
            max_system_tokens - 1 if reserve_eos_slot else max_system_tokens
        )
        for v_rows in by_variant.values():
            carry_seed = 0
            for r in v_rows:
                total += 1
                txt = str(r["target_text_v2"])
                pieces: list[str] = piece_fn(txt)
                max_sys_len = max(max_sys_len, len(pieces))
                mb = _MeasureBudget(carry_seed)
                s1_ok = len(pieces) <= eff_sys_limit
                if s1_ok:
                    for step_i, pc in enumerate(pieces, start=1):
                        if not mb.advance(pc, step_i, max_measure_tokens):
                            s1_ok = False
                            break
                        if mb.count is not None:
                            max_meas_len = max(max_meas_len, mb.count)
                    if s1_ok and not mb.can_end(max_measure_tokens):
                        s1_ok = False
                if not s1_ok:
                    stage1_fail += 1

                # Stage 2: replay exact _CandidateReader/_TokenBudget
                reader = _CandidateReader(
                    carry_seed,
                    max_measure_tokens=max_measure_tokens,
                    max_system_tokens=max_system_tokens,
                )
                try:
                    _ = reader.consume(pieces)
                    s2_ok = True
                except _LengthCapError:
                    s2_ok = False
                if not s2_ok:
                    stage2_fail += 1
                if s1_ok and s2_ok:
                    passed_both += 1

                probe_reader = _CandidateReader(
                    carry_seed,
                    max_measure_tokens=10**7,
                    max_system_tokens=10**7,
                )
                _ = probe_reader.consume(pieces)
                doc = parse_document(txt)
                owns_end = build_timeline(doc).frames[-1].owns_end  # type: ignore[arg-type]
                carry_seed = 0 if owns_end else probe_reader.budget.count
        rate = passed_both / total if total else 0.0
        return {
            "total_crops": total,
            "passed_both_stages": passed_both,
            "stage1_measure_budget_failures": stage1_fail,
            "stage2_token_budget_failures": stage2_fail,
            "two_stage_pass_rate": round(rate, 6),
            "max_observed_system_tokens": max_sys_len,
            "max_observed_measure_tokens": max_meas_len,
        }

    dom_res = _audit_stream(
        lambda txt: list(dom_tok.pieces(dom_tok.encode(txt))),
        reserve_eos_slot=True,
    )
    bpe_res = (
        _audit_stream(_bpe_pieces_incremental, reserve_eos_slot=True)
        if bpe_tok is not None
        else dom_res
    )
    return {
        "schema": "omr-w8-token-cap-audit-v1",
        "crops_jsonl_sha256": crops_sha,
        "max_measure_tokens": max_measure_tokens,
        "max_system_tokens": max_system_tokens,
        "domain_tokenizer": dom_res,
        "qwen35_bpe_tokenizer": bpe_res,
    }


class _WriteDebitor:
    """Track cumulative serialized write bytes across all saves/overwrites."""

    def __init__(self, max_bytes: int | None) -> None:
        self._limit = int(max_bytes) if max_bytes is not None else None
        self.spent = 0

    def debit(self, num_bytes: int) -> None:
        if num_bytes < 0:
            msg = "negative worker write debit"
            raise RuntimeError(msg)
        if self._limit is not None and self.spent + num_bytes > self._limit:
            msg = (
                f"cumulative worker writes ({self.spent + num_bytes} B) "
                f"exceed write allowance ({self._limit} B)"
            )
            raise RuntimeError(msg)
        self.spent += num_bytes

    def write_text(self, path: Path, content: str) -> None:
        raw = content.encode("utf-8")
        self.debit(len(raw))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


def _param_save_bytes(params: Sequence[Any]) -> int:
    return sum(int(p.numel()) * int(p.element_size()) for p in params) + 65_536


def _system_doc_to_standalone_xml(doc: SystemDocument) -> str | None:
    rebased = rebase_segment_to_origin([doc])
    pruned = prune_segment_cut_tails(rebased)
    if not pruned or list(pruned) != list(rebased):
        return None
    joined = assemble(pruned)
    if joined.status is not AssemblyStatus.SUCCESS or joined.score is None:
        return None
    try:
        return to_musicxml_text(joined.score)
    except (TextScoreError, ReviewRequiredError, ValueError):  # fmt: skip
        return None


def _is_duration_and_prefix_valid_slice(
    doc: SystemDocument,
    target_doc: SystemDocument | None,
) -> bool:
    if validate_document(doc):
        return False
    if target_doc is not None and (
        (doc.key, doc.time, doc.clefs)
        != (target_doc.key, target_doc.time, target_doc.clefs)
        or doc.carry_in != target_doc.carry_in
    ):
        return False
    cin = doc.carry_in
    if (
        cin.offset == 0
        and not cin.open
        and not cin.accidentals
        and not cin.event_counts
    ):
        rebased0 = rebase_segment_to_origin([doc])[0]
        pref = validate_system_prefix(
            [],
            rebased0,
            expected_page_system=(rebased0.page, rebased0.system),
            is_final_system=False,
        )
        return pref.status in {
            AssemblyStatus.SUCCESS,
            AssemblyStatus.NEEDS_PERSON,
        }
    return True


def compute_verifiable_system_reward(  # noqa: C901, PLR0912
    cand_text: str,
    target_text: str,
    *,
    expected_page_system: tuple[int, int],
    clean_eos: bool,
) -> dict[str, float]:
    """Compute bounded verifiable system reward in [0.0, 1.0].

    Formula (``docs/training-protocol.md`` W8 §2.4):
      R = 0.25 * parse_valid + 0.30 * duration_valid
          + 0.15 * clean_eos + 0.30 * (1.0 - d_norm)
    """
    eos_val = 1.0 if clean_eos else 0.0
    parse_val = 0.0
    dur_val = 0.0
    d_norm = 1.0

    try:
        parsed = parse_document(cand_text)
        if (
            isinstance(parsed, SystemDocument)
            and (parsed.page, parsed.system) == expected_page_system
        ):
            parse_val = 1.0
        else:
            parsed = None
    except TextScoreError:
        parsed = None

    target_doc: SystemDocument | None = None
    try:
        t_parsed = parse_document(target_text)
        if isinstance(t_parsed, SystemDocument):
            target_doc = t_parsed
    except TextScoreError:
        target_doc = None

    if parsed is not None and _is_duration_and_prefix_valid_slice(
        parsed, target_doc
    ):
        dur_val = 1.0

    if dur_val > 0.0 and parsed is not None:
        if cand_text.strip() == target_text.strip():
            d_norm = 0.0
        elif target_doc is not None:
            cand_xml = _system_doc_to_standalone_xml(parsed)
            ref_xml = _system_doc_to_standalone_xml(target_doc)
            if cand_xml is not None and ref_xml is not None:
                scorer_mod = import_module("sheet_music_omr.evaluation.scorer")
                comp_mod = import_module("sheet_music_omr.comparison")
                xml_mod = import_module("sheet_music_omr.evaluation.xml_merge")
                try:
                    sc = scorer_mod.score_prediction(cand_xml, ref_xml)
                    if sc.parse_valid and math.isfinite(sc.d_norm_whole):
                        d_norm = min(1.0, max(0.0, float(sc.d_norm_whole)))
                except (
                    TextScoreError,
                    MusicXmlError,
                    ValueError,
                    comp_mod.ScoreParseError,
                    xml_mod.CandidateNormalizationError,
                ):
                    d_norm = 1.0
            else:
                tok = TextScore2DomainTokenizer()
                c_ids = tok.encode(write_document(parsed))
                t_ids = tok.encode(write_document(target_doc))
                ratio = difflib.SequenceMatcher(None, c_ids, t_ids).ratio()
                d_norm = min(1.0, max(0.0, 1.0 - ratio))

    reward = (
        0.25 * parse_val
        + 0.30 * dur_val
        + 0.15 * eos_val
        + 0.30 * (1.0 - d_norm)
    )
    return {
        "reward": round(float(reward), 6),
        "parse_valid": parse_val,
        "duration_valid": dur_val,
        "clean_eos": eos_val,
        "d_norm": round(float(d_norm), 6),
    }


def _make_reward_evaluator(
    cfg: Mapping[str, Any],
) -> Callable[[str, str, tuple[int, int], int], dict[str, float]]:
    req_fd_raw = cfg.get("reward_req_fd")
    resp_fd_raw = cfg.get("reward_resp_fd")
    if req_fd_raw is None or resp_fd_raw is None:
        return lambda c, t, ps, eos_flag: compute_verifiable_system_reward(
            c, t, expected_page_system=ps, clean_eos=bool(eos_flag)
        )
    req_fp = os.fdopen(int(req_fd_raw), "w", encoding="utf-8", buffering=1)
    resp_fp = os.fdopen(int(resp_fd_raw), "r", encoding="utf-8")

    def _remote_eval(
        cand_txt: str,
        tgt_txt: str,
        ps: tuple[int, int],
        eos_flag: int,
    ) -> dict[str, float]:
        req_fp.write(
            json.dumps(
                {
                    "cand_text": cand_txt,
                    "target_text": tgt_txt,
                    "expected_page_system": [ps[0], ps[1]],
                    "clean_eos": bool(eos_flag),
                },
                separators=(",", ":"),
            )
            + "\n"
        )
        req_fp.flush()
        line = resp_fp.readline()
        if not line:
            msg = "parent reward server closed pipe unexpectedly"
            raise RuntimeError(msg)
        return cast("dict[str, float]", json.loads(line))

    return _remote_eval


def _perturb_system_text(target_text: str, mode: int) -> tuple[str, bool]:
    if mode % 4 == 0:
        return target_text, True
    if mode % 4 == 1:
        return target_text.replace("C4/", "D4/", 1), True
    if mode % 4 == 2:  # noqa: PLR2004
        return target_text + "\n1.1: C4/4\n", True
    return target_text[: max(10, len(target_text) // 2)], False


def run_reward_benchmark_100(cfg: Mapping[str, Any]) -> dict[str, object]:
    """Benchmark 100 verifiable system-level reward calls."""
    synth_val_dir = Path(str(cfg["synth_val_dir"]))
    if not bool(cfg.get("tiny_fixture", False)):
        verify_frozen_w6_crops_50k(synth_val_dir.parent)
    rows = load_packaged_crop_manifest(synth_val_dir)
    if not rows:
        msg = "empty synth_val manifest for reward benchmark"
        raise ValueError(msg)
    n_calls = int(cfg.get("num_calls", 100))
    latencies_ms: list[float] = []
    rewards: list[float] = []
    t_total0 = time.perf_counter()
    for i in range(n_calls):
        row = rows[i % len(rows)]
        tgt = str(row["target_text_v2"])
        coords = tuple(
            int(x) for x in cast("Sequence[int]", row["page_system_tuple"])
        )
        cand, clean_eos = _perturb_system_text(tgt, i)
        t0 = time.perf_counter()
        rep = compute_verifiable_system_reward(
            cand,
            tgt,
            expected_page_system=(coords[0], coords[1]),
            clean_eos=clean_eos,
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        rewards.append(rep["reward"])
    elapsed = max(1e-9, time.perf_counter() - t_total0)
    arr = np.asarray(latencies_ms, dtype=np.float64)
    return {
        "schema": "omr-w8-reward-benchmark-v1",
        "num_calls": n_calls,
        "elapsed_sec": round(elapsed, 4),
        "calls_per_sec": round(n_calls / elapsed, 2),
        "mean_ms": round(float(np.mean(arr)), 3),
        "p50_ms": round(float(np.percentile(arr, 50)), 3),
        "p95_ms": round(float(np.percentile(arr, 95)), 3),
        "max_ms": round(float(np.max(arr)), 3),
        "mean_reward": round(float(np.mean(rewards)), 6),
    }


def _build_3_to_1_schedule(
    synth_rows: Sequence[Mapping[str, object]],
    real_rows: Sequence[Mapping[str, object]],
    seed: int,
) -> list[tuple[Mapping[str, object], str]]:
    if not synth_rows:
        msg = "empty synth_train manifest in _build_3_to_1_schedule"
        raise ValueError(msg)
    rng = random.Random(seed)  # noqa: S311
    synth_dicts = [dict(r) for r in synth_rows]
    synth_interleaved = _interleave_musescore_rows(synth_dicts, seed)
    if not real_rows:
        return [(r, "synth") for r in synth_interleaved]
    real_shuf = list(real_rows)
    rng.shuffle(real_shuf)
    schedule: list[tuple[Mapping[str, object], str]] = []
    s_cur = 0
    for r_row in real_shuf:
        for _ in range(3):
            schedule.append(
                (synth_interleaved[s_cur % len(synth_interleaved)], "synth")
            )
            s_cur += 1
        schedule.append((r_row, "real"))
    return schedule


def _run_w8_train_flywheel(  # noqa: C901, PLR0912, PLR0915
    cfg: Mapping[str, Any],
    debitor: _WriteDebitor,
    on_heartbeat: Callable[[int], None] | None = None,
) -> dict[str, object]:
    """Fine-tune Arm A or B on 3:1 synth:real mix with open-reading masks."""
    torch = import_module("torch")
    t0 = time.monotonic()
    seed = int(cfg.get("seed", 42))
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    arm = str(cfg.get("arm", "arm-a"))
    synth_dir = Path(str(cfg["synth_dataset_dir"]))
    synth_digests: dict[str, str] = {}
    if not bool(cfg.get("tiny_fixture", False)):
        synth_digests = verify_frozen_w6_crops_50k(synth_dir)
    synth_root = synth_dir.parent
    synth_train = load_packaged_crop_manifest(synth_dir / "synth_train")
    synth_val = load_packaged_crop_manifest(synth_dir / "synth_val")
    if not synth_train or not synth_val:
        msg = "empty synthetic crop manifest in _run_w8_train_flywheel"
        raise ValueError(msg)

    real_rows: list[dict[str, object]] = []
    real_root_raw = cfg.get("real_crops_root")
    real_manifest_raw = cfg.get("real_rows_json")
    if real_manifest_raw is not None:
        real_rows = json.loads(
            Path(str(real_manifest_raw)).read_text(encoding="utf-8")
        )
    real_root = Path(str(real_root_raw)) if real_root_raw else synth_root

    out_dir = Path(str(cfg["output_dir"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    best_dir = out_dir / "best"
    last_dir = out_dir / "last"

    lr = float(cfg.get("lr", 1.5e-5))
    grad_accum = max(1, int(cfg.get("grad_accum", 8)))
    max_steps = max(1, int(cfg.get("max_steps", 120)))
    eval_every = max(1, int(cfg.get("eval_every", max(30, max_steps // 4))))
    max_val_rows = int(cfg.get("max_val_rows", 64))

    schedule = _build_3_to_1_schedule(synth_train, real_rows, seed)
    history: list[dict[str, object]] = []
    best_val = math.inf
    hb_idx = 0

    if arm == "arm-a":
        model, proc, family = _load_arm_a_for_worker(cfg, for_training=True)
        trainable = [p for p in model.parameters() if p.requires_grad]
        one_ckpt_b = _param_save_bytes(trainable)
        optimizer = torch.optim.AdamW(trainable, lr=lr, weight_decay=0.01)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=max_steps, eta_min=lr * 0.1
        )
        step = 0
        accum = 0
        running_loss = 0.0
        cursor = 0
        optimizer.zero_grad(set_to_none=True)
        while step < max_steps:
            row, src_kind = schedule[cursor % len(schedule)]
            cursor += 1
            if cursor % len(schedule) == 0:
                schedule = _build_3_to_1_schedule(
                    synth_train, real_rows, seed + cursor // len(schedule)
                )
            ds_root = real_root if src_kind == "real" else synth_root
            masked_ords = cast(
                "Sequence[int]", row.get("masked_measure_ordinals", ())
            )
            rep = run_arm_a_manifest_train_step(
                model,
                proc,
                family,
                row,
                ds_root,
                allow_position_bpe_mask=True,
                masked_measure_ordinals=masked_ords,
                backward=True,
                grad_scale=1.0 / grad_accum,
                strict_grad_check=False,
            )
            if rep.get("skipped") or rep.get("loss") is None:
                continue
            running_loss += float(cast("float", rep["loss"])) / grad_accum
            accum += 1
            if accum < grad_accum:
                continue
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1
            if on_heartbeat is not None and step < max_steps:
                on_heartbeat(hb_idx)
                hb_idx += 1
            if step % eval_every == 0 or step == max_steps:
                val_loss = _eval_arm_a_val_loss(
                    model,
                    proc,
                    family,
                    synth_val,
                    synth_root,
                    max_eval_rows=max_val_rows,
                )
                history.append(
                    {
                        "step": step,
                        "train_loss": round(running_loss, 6),
                        "val_loss": round(val_loss, 6),
                        "elapsed_sec": round(time.monotonic() - t0, 2),
                    }
                )
                if val_loss <= best_val:
                    best_val = val_loss
                    debitor.debit(one_ckpt_b)
                    model.save_pretrained(
                        best_dir,
                        safe_serialization=True,
                        save_embedding_layers=False,
                    )
            running_loss = 0.0
            accum = 0
        debitor.debit(one_ckpt_b)
        model.save_pretrained(
            last_dir, safe_serialization=True, save_embedding_layers=False
        )
        if not best_dir.exists():
            debitor.debit(one_ckpt_b)
            model.save_pretrained(
                best_dir, safe_serialization=True, save_embedding_layers=False
            )
    elif arm == "arm-b":
        st_save = import_module("safetensors.torch").save_file
        ckpt_dir = Path(str(cfg["checkpoint_dir"]))
        meta_cfg = json.loads(
            (ckpt_dir / "arm_b_config.json").read_text(encoding="utf-8")
        )
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model, pad_mult = _build_arm_b_model(
            meta_cfg, weights_dir=None, checkpoint_dir=ckpt_dir
        )
        model = model.to(device)
        tokenizer = TextScore2DomainTokenizer()
        trainable = [p for p in model.parameters() if p.requires_grad]
        one_ckpt_b = _param_save_bytes(list(model.parameters()))
        optimizer = torch.optim.AdamW(trainable, lr=lr, weight_decay=0.01)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=max_steps, eta_min=lr * 0.1
        )
        best_dir.mkdir(parents=True, exist_ok=True)
        last_dir.mkdir(parents=True, exist_ok=True)
        step = 0
        accum = 0
        running_loss = 0.0
        cursor = 0
        optimizer.zero_grad(set_to_none=True)
        while step < max_steps:
            row, src_kind = schedule[cursor % len(schedule)]
            cursor += 1
            ds_root = real_root if src_kind == "real" else synth_root
            masked_ords = cast(
                "Sequence[int]", row.get("masked_measure_ordinals", ())
            )
            rep = run_arm_b_manifest_train_step(
                model,
                tokenizer,
                row,
                ds_root,
                pad_to_multiple=pad_mult,
                masked_measure_ordinals=masked_ords,
                backward=True,
                grad_scale=1.0 / grad_accum,
                strict_grad_check=False,
            )
            if rep.get("skipped") or rep.get("loss") is None:
                continue
            running_loss += float(cast("float", rep["loss"])) / grad_accum
            accum += 1
            if accum < grad_accum:
                continue
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1
            if on_heartbeat is not None and step < max_steps:
                on_heartbeat(hb_idx)
                hb_idx += 1
            if step % eval_every == 0 or step == max_steps:
                model.eval()
                v_losses: list[float] = []
                with torch.no_grad():
                    for vrow in synth_val[:max_val_rows]:
                        vrep = run_arm_b_manifest_train_step(
                            model,
                            tokenizer,
                            vrow,
                            synth_root,
                            pad_to_multiple=pad_mult,
                            backward=False,
                            strict_grad_check=False,
                        )
                        if vrep.get("loss") is not None:
                            v_losses.append(float(cast("float", vrep["loss"])))
                val_loss = float(np.mean(v_losses)) if v_losses else math.inf
                history.append(
                    {
                        "step": step,
                        "train_loss": round(running_loss, 6),
                        "val_loss": round(val_loss, 6),
                        "elapsed_sec": round(time.monotonic() - t0, 2),
                    }
                )
                if val_loss <= best_val:
                    best_val = val_loss
                    debitor.debit(one_ckpt_b)
                    st_save(
                        {
                            k: v.contiguous()
                            for k, v in model.state_dict().items()
                        },
                        str(best_dir / "model.safetensors"),
                    )
                    debitor.write_text(
                        best_dir / "arm_b_config.json",
                        json.dumps(meta_cfg, indent=2) + "\n",
                    )
            running_loss = 0.0
            accum = 0
        debitor.debit(one_ckpt_b)
        st_save(
            {k: v.contiguous() for k, v in model.state_dict().items()},
            str(last_dir / "model.safetensors"),
        )
        debitor.write_text(
            last_dir / "arm_b_config.json",
            json.dumps(meta_cfg, indent=2) + "\n",
        )
    else:
        msg = f"unsupported arm: {arm!r}"
        raise ValueError(msg)

    peak_vram = (
        int(torch.cuda.max_memory_allocated())
        if torch.cuda.is_available()
        else 0
    )
    summary: dict[str, object] = {
        "schema": "omr-w8-flywheel-train-v1",
        "arm": arm,
        "synth_dataset_digests": synth_digests,
        "real_row_count": len(real_rows),
        "steps": max_steps,
        "grad_accum": grad_accum,
        "lr": lr,
        "best_val_loss": round(best_val, 6)
        if math.isfinite(best_val)
        else None,
        "peak_vram_bytes": peak_vram,
        "elapsed_sec": round(time.monotonic() - t0, 2),
        "best_checkpoint": str(best_dir),
        "last_checkpoint": str(last_dir),
        "history": history,
    }
    debitor.write_text(
        out_dir / "train_summary.json",
        json.dumps(summary, indent=2) + "\n",
    )
    summary["total_worker_written_bytes"] = debitor.spent
    return summary


def _make_sample_cap_stopper(  # noqa: PLR0913
    tok: Any,  # noqa: ANN401
    *,
    prompt_len: int,
    pad_id: int,
    eos_list: Sequence[int],
    max_measure_tokens: int,
    max_system_tokens: int,
) -> dict[str, Any]:
    if not eos_list:
        return {}
    try:
        tr_mod = import_module("transformers")
    except ModuleNotFoundError:
        return {}
    lp_base = getattr(tr_mod, "LogitsProcessor", None)
    lp_list_cls = getattr(tr_mod, "LogitsProcessorList", None)
    if lp_base is None or lp_list_cls is None:
        return {}
    eos_set = set(eos_list)
    single_cache: dict[int, str] = {}

    class _SampleCapStopper(lp_base):  # type: ignore[misc, valid-type]
        def __call__(
            self,
            input_ids: Any,  # noqa: ANN401
            scores: Any,  # noqa: ANN401
        ) -> Any:  # noqa: ANN401
            g_len = int(input_ids.shape[-1]) - prompt_len
            if g_len <= max_measure_tokens or g_len % 16 != 0:
                return scores
            rows = input_ids[:, prompt_len:].cpu().tolist()
            capped_rows = [
                b_i
                for b_i, r in enumerate(rows)
                if not any(t in eos_set for t in r)
                and _is_arm_a_prefix_irreversibly_capped(
                    r,
                    tok,
                    single_cache,
                    pad_id=pad_id,
                    eos_set=eos_set,
                    carry_measure_tokens=0,
                    max_measure_tokens=max_measure_tokens,
                    max_system_tokens=max_system_tokens,
                )
            ]
            if not capped_rows:
                return scores
            out_s = scores.clone()
            for b_i in capped_rows:
                out_s[b_i, :] = -1e8
                out_s[b_i, int(eos_list[0])] = 0.0
            return out_s

    return {"logits_processor": lp_list_cls([_SampleCapStopper()])}


def _sample_arm_a_group(  # noqa: C901, PLR0913, PLR0915
    model: Any,  # noqa: ANN401
    proc: Any,  # noqa: ANN401
    family: ArmAFamily,
    row: Mapping[str, object],
    dataset_root: Path,
    *,
    group_size: int = 4,
    temperature: float = 0.8,
    max_measure_tokens: int = W8_MAX_MEASURE_TOKENS,
    max_system_tokens: int = W8_MAX_SYSTEM_TOKENS,
) -> tuple[Any, int, list[tuple[list[int], str, bool]]]:
    torch = import_module("torch")
    crop = _read_crop(row, dataset_root)
    prompt_state = _manifest_prompt(row)
    messages = _arm_a_messages(prompt_state)
    chat_text = format_arm_a_chat(family, proc, messages)
    batch = _arm_a_batch(proc, crop, chat_text, model)
    prompt_len = int(batch["input_ids"].shape[-1])
    tok = getattr(proc, "tokenizer", proc)
    eos_id = (
        int(tok.eos_token_id)
        if getattr(tok, "eos_token_id", None) is not None
        else int(getattr(proc, "eos_token_id", 2))
    )
    eos_set: set[int] = {eos_id}
    eos_raw = getattr(
        getattr(model, "generation_config", None), "eos_token_id", None
    )
    if isinstance(eos_raw, int):
        eos_set.add(eos_raw)
    elif isinstance(eos_raw, (list, tuple, set)):
        eos_set.update(int(x) for x in eos_raw)
    eos_list = sorted(eos_set)
    pad_id = (
        int(tok.pad_token_id)
        if getattr(tok, "pad_token_id", None) is not None
        else eos_id
    )
    sample_extra_kwargs = _make_sample_cap_stopper(
        tok,
        prompt_len=prompt_len,
        pad_id=pad_id,
        eos_list=eos_list,
        max_measure_tokens=max_measure_tokens,
        max_system_tokens=max_system_tokens,
    )

    was_training = model.training
    model.eval()
    with torch.inference_mode():
        seqs = model.generate(
            **batch,
            max_new_tokens=max_system_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=0.95,
            num_return_sequences=group_size,
            use_cache=True,
            pad_token_id=pad_id,
            eos_token_id=eos_list,
            **sample_extra_kwargs,
        )
    if was_training:
        model.train()

    samples: list[tuple[list[int], str, bool]] = []
    for g_idx in range(seqs.shape[0]):
        raw_ids = [int(t) for t in seqs[g_idx, prompt_len:].tolist()]
        kept_ids: list[int] = []
        pieces: list[str] = []
        inc_dec = _IncrementalBpeDecoder(tok)
        mb = _MeasureBudget(0)
        hit_eos = False
        capped = False
        for tid in raw_ids:
            if tid in eos_set:
                hit_eos = True
                kept_ids.append(tid)
                if pieces and (rem := inc_dec.flush_remainder()):
                    pieces[-1] += rem
                if not mb.can_end(max_measure_tokens):
                    capped = True
                break
            if tid == pad_id and kept_ids:
                continue
            kept_ids.append(tid)
            piece = inc_dec.push(tid)
            pieces.append(piece)
            if len(pieces) > max_system_tokens or not mb.advance(
                piece, len(pieces), max_measure_tokens
            ):
                capped = True
                break
        if not hit_eos and pieces and (rem := inc_dec.flush_remainder()):
            pieces[-1] += rem
        if (
            family == "qwen3_5"
            and hit_eos
            and not capped
            and pieces
            and not "".join(pieces).endswith("\n")
        ):
            # Restore trailing LF stripped by Qwen3.5 chat_template `|trim`
            pieces[-1] = f"{pieces[-1]}\n"
        samples.append(
            (kept_ids, "".join(pieces), bool(hit_eos and not capped))
        )
    return batch, prompt_len, samples


def _sequence_token_logprobs(
    model: Any,  # noqa: ANN401
    prompt_batch: Mapping[str, Any],
    gen_ids: Sequence[int],
    *,
    grad_enabled: bool,
) -> Any:  # noqa: ANN401
    torch = import_module("torch")
    device = prompt_batch["input_ids"].device
    p_ids = prompt_batch["input_ids"]
    p_len = int(p_ids.shape[-1])
    g_tensor = torch.tensor([list(gen_ids)], dtype=p_ids.dtype, device=device)
    full_ids = torch.cat([p_ids, g_tensor], dim=-1)
    full_mask = torch.cat(
        [
            prompt_batch["attention_mask"],
            torch.ones_like(
                g_tensor, dtype=prompt_batch["attention_mask"].dtype
            ),
        ],
        dim=-1,
    )
    fwd_kwargs = dict(prompt_batch)
    fwd_kwargs["input_ids"] = full_ids
    fwd_kwargs["attention_mask"] = full_mask
    if (
        "mm_token_type_ids" in fwd_kwargs
        and fwd_kwargs["mm_token_type_ids"] is not None
    ):
        mm_ids = fwd_kwargs["mm_token_type_ids"]
        fwd_kwargs["mm_token_type_ids"] = torch.cat(
            [mm_ids, torch.zeros_like(g_tensor, dtype=mm_ids.dtype)],
            dim=-1,
        )
    ctx = torch.enable_grad() if grad_enabled else torch.no_grad()
    with ctx:
        logits = model(**fwd_kwargs, use_cache=False, return_dict=True).logits
        step_bf16 = logits[0, p_len - 1 : p_len - 1 + len(gen_ids), :]
        tgt_1d = g_tensor[0]
        if int(tgt_1d.shape[0]) == 0:
            del logits
            return tgt_1d.float()
        if not grad_enabled:
            n_tok = int(tgt_1d.shape[0])
            out = torch.empty(
                (n_tok,), dtype=torch.float32, device=step_bf16.device
            )
            for s_i in range(0, n_tok, 256):
                e_i = min(n_tok, s_i + 256)
                c_lp = torch.nn.functional.log_softmax(
                    step_bf16[s_i:e_i].float(), dim=-1
                )
                out[s_i:e_i] = c_lp.gather(
                    -1, tgt_1d[s_i:e_i].unsqueeze(-1)
                ).squeeze(-1)
            del logits
            return out

        class _ChunkedTokenLogProbs(torch.autograd.Function):
            @staticmethod
            def forward(
                aut_ctx: Any,  # noqa: ANN401
                step_in: Any,  # noqa: ANN401
                target_ids: Any,  # noqa: ANN401
            ) -> Any:  # noqa: ANN401
                aut_ctx.save_for_backward(step_in, target_ids)
                n_tok = int(target_ids.shape[0])
                res = torch.empty(
                    (n_tok,), dtype=torch.float32, device=step_in.device
                )
                for s_i in range(0, n_tok, 256):
                    e_i = min(n_tok, s_i + 256)
                    c_lp = torch.nn.functional.log_softmax(
                        step_in[s_i:e_i].float(), dim=-1
                    )
                    res[s_i:e_i] = c_lp.gather(
                        -1, target_ids[s_i:e_i].unsqueeze(-1)
                    ).squeeze(-1)
                return res

            @staticmethod
            def backward(
                aut_ctx: Any,  # noqa: ANN401
                grad_out: Any,  # noqa: ANN401
            ) -> tuple[Any, None]:
                step_in, target_ids = aut_ctx.saved_tensors
                n_tok = int(target_ids.shape[0])
                grad_in = torch.empty_like(step_in)
                ones = torch.ones(
                    (256, 1), dtype=torch.float32, device=step_in.device
                )
                for s_i in range(0, n_tok, 256):
                    e_i = min(n_tok, s_i + 256)
                    g_chunk = step_in[s_i:e_i].float().softmax(dim=-1).neg_()
                    g_chunk.scatter_add_(
                        -1, target_ids[s_i:e_i].unsqueeze(-1), ones[: e_i - s_i]
                    )
                    g_chunk.mul_(grad_out[s_i:e_i].float().unsqueeze(-1))
                    grad_in[s_i:e_i].copy_(g_chunk.to(dtype=step_in.dtype))
                return grad_in, None

        res_lp = _ChunkedTokenLogProbs.apply(step_bf16, tgt_1d)
        del logits
        return res_lp


def _run_w8_grpo_probe_and_train(  # noqa: C901, PLR0912, PLR0915
    cfg: Mapping[str, Any],
    debitor: _WriteDebitor,
    on_heartbeat: Callable[[int], None] | None = None,
) -> dict[str, object]:
    """Run 200-prompt G=4 variance probe and token-normalized DAPO/GRPO."""
    torch = import_module("torch")
    t0 = time.monotonic()
    seed = int(cfg.get("seed", 42))
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    synth_dir = Path(str(cfg["synth_dataset_dir"]))
    synth_digests: dict[str, str] = {}
    if not bool(cfg.get("tiny_fixture", False)):
        synth_digests = verify_frozen_w6_crops_50k(synth_dir)
    synth_root = synth_dir.parent
    synth_train = load_packaged_crop_manifest(synth_dir / "synth_train")
    if not synth_train:
        msg = "empty synth_train manifest in _run_w8_grpo_probe_and_train"
        raise ValueError(msg)
    out_dir = Path(str(cfg["output_dir"]))
    out_dir.mkdir(parents=True, exist_ok=True)

    probe_prompts = int(cfg.get("probe_prompts", 200))
    group_size = int(cfg.get("group_size", 4))
    temperature = float(cfg.get("temperature", 0.8))
    min_var_frac = float(cfg.get("min_variance_fraction", 0.10))
    max_rl_steps = int(cfg.get("max_rl_steps", 80))
    beta_kl = float(cfg.get("beta_kl", 0.01))
    lr = float(cfg.get("lr", 5e-6))
    max_meas = int(cfg.get("max_measure_tokens", W8_MAX_MEASURE_TOKENS))
    max_sys = int(cfg.get("max_system_tokens", W8_MAX_SYSTEM_TOKENS))
    eval_reward = _make_reward_evaluator(cfg)

    model, proc, family = _load_arm_a_for_worker(cfg, for_training=True)
    has_sft_ref = False
    adapter_dir_raw = cfg.get("checkpoint_dir")
    if adapter_dir_raw is not None and hasattr(model, "load_adapter"):
        model.load_adapter(
            Path(str(adapter_dir_raw)),
            adapter_name="sft_ref",
            is_trainable=False,
        )
        model.set_adapter("default")
        has_sft_ref = True

    schedule = _interleave_musescore_rows(synth_train, seed)
    probe_rows = [schedule[i % len(schedule)] for i in range(probe_prompts)]
    nonzero_std_count = 0
    probe_rewards_all: list[float] = []
    hb_idx = 0

    for p_idx, row in enumerate(probe_rows):
        coords = tuple(
            int(x) for x in cast("Sequence[int]", row["page_system_tuple"])
        )
        tgt = str(row["target_text_v2"])
        _, _, samples = _sample_arm_a_group(
            model,
            proc,
            family,
            row,
            synth_root,
            group_size=group_size,
            temperature=temperature,
            max_measure_tokens=max_meas,
            max_system_tokens=max_sys,
        )
        g_rews = [
            eval_reward(txt, tgt, (coords[0], coords[1]), int(clean_eos))[
                "reward"
            ]
            for _, txt, clean_eos in samples
        ]
        probe_rewards_all.extend(g_rews)
        if float(np.std(g_rews)) > 1e-6:  # noqa: PLR2004
            nonzero_std_count += 1
        if on_heartbeat is not None and (p_idx + 1) % 10 == 0:
            on_heartbeat(hb_idx)
            hb_idx += 1

    var_frac = nonzero_std_count / max(1, probe_prompts)
    probe_report = {
        "schema": "omr-w8-grpo-variance-probe-v1",
        "probe_prompts": probe_prompts,
        "group_size": group_size,
        "temperature": temperature,
        "nonzero_std_prompts": nonzero_std_count,
        "nonzero_std_fraction": round(var_frac, 6),
        "min_variance_fraction_gate": min_var_frac,
        "passes_variance_gate": var_frac >= min_var_frac,
        "mean_probe_reward": round(float(np.mean(probe_rewards_all)), 6),
        "elapsed_sec": round(time.monotonic() - t0, 2),
    }
    debitor.write_text(
        out_dir / "variance_probe.json",
        json.dumps(probe_report, indent=2) + "\n",
    )
    if var_frac < min_var_frac or max_rl_steps <= 0:
        early_summary: dict[str, object] = {
            "schema": "omr-w8-grpo-summary-v1",
            "status": (
                "skipped_low_variance"
                if var_frac < min_var_frac
                else "probe_only"
            ),
            "synth_dataset_digests": synth_digests,
            "variance_probe": probe_report,
            "rl_steps_completed": 0,
        }
        debitor.write_text(
            out_dir / "grpo_summary.json",
            json.dumps(early_summary, indent=2) + "\n",
        )
        early_summary["total_worker_written_bytes"] = debitor.spent
        return early_summary

    trainable = [p for p in model.parameters() if p.requires_grad]
    one_ckpt_b = _param_save_bytes(trainable)
    optimizer = torch.optim.AdamW(trainable, lr=lr, weight_decay=0.0)
    history: list[dict[str, object]] = []
    rl_step = 0
    cursor = probe_prompts
    max_attempts = max_rl_steps * 4
    attempts = 0
    best_running_reward = -math.inf
    best_dir = out_dir / "best"
    last_dir = out_dir / "last"

    while rl_step < max_rl_steps and attempts < max_attempts:
        row = schedule[cursor % len(schedule)]
        cursor += 1
        attempts += 1
        coords = tuple(
            int(x) for x in cast("Sequence[int]", row["page_system_tuple"])
        )
        tgt = str(row["target_text_v2"])
        p_batch, _, samples = _sample_arm_a_group(
            model,
            proc,
            family,
            row,
            synth_root,
            group_size=group_size,
            temperature=temperature,
            max_measure_tokens=max_meas,
            max_system_tokens=max_sys,
        )
        valid_samples = [(ids, txt, eos) for ids, txt, eos in samples if ids]
        if len(valid_samples) < 2:  # noqa: PLR2004
            continue
        rews = [
            eval_reward(txt, tgt, (coords[0], coords[1]), int(eos))["reward"]
            for _, txt, eos in valid_samples
        ]
        std_r = float(np.std(rews))
        if std_r <= 1e-6:  # noqa: PLR2004
            continue
        mean_r = float(np.mean(rews))
        advs = [(r - mean_r) / (std_r + 1e-6) for r in rews]

        optimizer.zero_grad(set_to_none=True)
        total_tokens = sum(len(ids) for ids, _, _ in valid_samples)
        step_loss_val = 0.0
        kl_vals: list[float] = []
        for (gen_ids, _, _), adv in zip(valid_samples, advs, strict=True):
            if has_sft_ref:
                model.set_adapter("sft_ref")
                ref_lp = _sequence_token_logprobs(
                    model, p_batch, gen_ids, grad_enabled=False
                )
                model.set_adapter("default")
            else:
                ref_lp = None

            model.train()
            cur_lp = _sequence_token_logprobs(
                model, p_batch, gen_ids, grad_enabled=True
            )
            pg_term = -float(adv) * cur_lp.sum() / max(1, total_tokens)
            if ref_lp is not None:
                # Schulman non-negative KL: exp(ref - cur) - (ref - cur) - 1
                diff = (ref_lp - cur_lp).clamp(min=-10.0, max=10.0)
                kl_per_tok = torch.exp(diff) - diff - 1.0
                kl_term = beta_kl * kl_per_tok.sum() / max(1, total_tokens)
                kl_vals.append(float(kl_per_tok.mean().detach().item()))
                traj_loss = pg_term + kl_term
            else:
                traj_loss = pg_term
            traj_loss.backward()
            step_loss_val += float(traj_loss.detach().item())

        torch.nn.utils.clip_grad_norm_(trainable, 1.0)
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        rl_step += 1
        history.append(
            {
                "step": rl_step,
                "mean_group_reward": round(mean_r, 6),
                "std_group_reward": round(std_r, 6),
                "mean_kl": round(float(np.mean(kl_vals)), 6)
                if kl_vals
                else 0.0,
                "loss": round(step_loss_val, 6),
                "elapsed_sec": round(time.monotonic() - t0, 2),
            }
        )
        if mean_r >= best_running_reward:
            best_running_reward = mean_r
            debitor.debit(one_ckpt_b)
            if has_sft_ref:
                model.set_adapter("default")
                model.save_pretrained(
                    best_dir,
                    selected_adapters=["default"],
                    safe_serialization=True,
                    save_embedding_layers=False,
                )
            else:
                model.save_pretrained(
                    best_dir,
                    safe_serialization=True,
                    save_embedding_layers=False,
                )
        if on_heartbeat is not None:
            on_heartbeat(hb_idx)
            hb_idx += 1

    if has_sft_ref and hasattr(model, "delete_adapter"):
        model.set_adapter("default")
        model.delete_adapter("sft_ref")
    for d in (best_dir, last_dir):
        shutil.rmtree(d / "sft_ref", ignore_errors=True)
    debitor.debit(one_ckpt_b)
    model.save_pretrained(
        last_dir, safe_serialization=True, save_embedding_layers=False
    )
    if not best_dir.exists():
        debitor.debit(one_ckpt_b)
        model.save_pretrained(
            best_dir, safe_serialization=True, save_embedding_layers=False
        )
    shutil.rmtree(best_dir / "sft_ref", ignore_errors=True)
    shutil.rmtree(last_dir / "sft_ref", ignore_errors=True)

    summary: dict[str, object] = {
        "schema": "omr-w8-grpo-summary-v1",
        "status": "completed",
        "synth_dataset_digests": synth_digests,
        "variance_probe": probe_report,
        "rl_steps_completed": rl_step,
        "rollout_attempts": attempts,
        "beta_kl": beta_kl,
        "lr": lr,
        "best_checkpoint": str(best_dir),
        "last_checkpoint": str(last_dir),
        "history": history,
        "elapsed_sec": round(time.monotonic() - t0, 2),
    }
    debitor.write_text(
        out_dir / "grpo_summary.json",
        json.dumps(summary, indent=2) + "\n",
    )
    summary["total_worker_written_bytes"] = debitor.spent
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for bounded offline W8 training/benchmark worker."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        sys.stderr.write("usage: w8_worker <job.json>\n")
        return 2

    cfg = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    mode = str(cfg["mode"])
    out_json = Path(str(cfg["output_json"]))
    max_b = cfg.get("max_output_bytes")
    debitor = _WriteDebitor(int(max_b) if max_b is not None else None)

    def _log_progress(idx: int) -> None:
        sys.stderr.write(f"w8_worker:{mode}:progress={idx}\n")
        sys.stderr.flush()

    if mode == "train-flywheel":
        res = _run_w8_train_flywheel(cfg, debitor, on_heartbeat=_log_progress)
    elif mode == "benchmark-reward":
        res = run_reward_benchmark_100(cfg)
    elif mode == "grpo-probe-and-train":
        res = _run_w8_grpo_probe_and_train(
            cfg, debitor, on_heartbeat=_log_progress
        )
    else:
        msg = f"unknown W8 worker mode: {mode!r}"
        raise ValueError(msg)

    out_json.parent.mkdir(parents=True, exist_ok=True)
    payload_probe = (json.dumps(res, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    debitor.debit(len(payload_probe) + 64)
    res["total_worker_written_bytes"] = debitor.spent
    payload = (json.dumps(res, indent=2, sort_keys=True) + "\n").encode("utf-8")
    tmp_out = out_json.with_name(f".{out_json.name}.{os.getpid()}.tmp")
    with tmp_out.open("wb") as fp:
        fp.write(payload)
        fp.flush()
        os.fsync(fp.fileno())
    tmp_out.replace(out_json)

    if mode != "benchmark-reward":
        torch = import_module("torch")
        if torch.cuda.is_available():
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
