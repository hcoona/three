"""Isolated offline W8 flywheel SFT, reward benchmark and DAPO/GRPO worker."""

from __future__ import annotations

import json
import math
import os
import random
import sys
import time
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from sheet_music_omr.assembly import AssemblyStatus, assemble
from sheet_music_omr.comparison import ProtocolDefectError, ScoreParseError
from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.edition import (
    prune_segment_cut_tails,
    rebase_segment_to_origin,
)
from sheet_music_omr.evaluation.scorer import score_prediction
from sheet_music_omr.evaluation.xml_merge import CandidateNormalizationError
from sheet_music_omr.model import SystemDocument
from sheet_music_omr.musicxml_forward import (
    ReviewRequiredError,
    to_musicxml_text,
)
from sheet_music_omr.musicxml_reverse import MusicXmlError
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import validate_document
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
    _load_arm_a_for_worker,
)
from sheet_music_omr.training.w8_ledgers import (
    W8_MAX_MEASURE_TOKENS,
    W8_MAX_SYSTEM_TOKENS,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence


def _system_doc_to_standalone_xml(doc: SystemDocument) -> str | None:
    rebased = rebase_segment_to_origin([doc])
    pruned = prune_segment_cut_tails(rebased)
    if not pruned:
        return None
    joined = assemble(pruned)
    if joined.status is not AssemblyStatus.SUCCESS or joined.score is None:
        return None
    try:
        return to_musicxml_text(joined.score)
    except TextScoreError, ReviewRequiredError, ValueError:
        return None


def compute_verifiable_system_reward(  # noqa: C901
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

    cand_xml: str | None = None
    if parsed is not None and not validate_document(parsed):
        cand_xml = _system_doc_to_standalone_xml(parsed)
        if cand_xml is not None:
            dur_val = 1.0

    if dur_val > 0.0 and parsed is not None:
        if cand_text.strip() == target_text.strip():
            d_norm = 0.0
        elif cand_xml is not None:
            try:
                target_doc = parse_document(target_text)
                if isinstance(target_doc, SystemDocument):
                    ref_xml = _system_doc_to_standalone_xml(target_doc)
                    if ref_xml is not None:
                        sc = score_prediction(cand_xml, ref_xml)
                        if sc.parse_valid and math.isfinite(sc.d_norm_whole):
                            d_norm = min(1.0, max(0.0, float(sc.d_norm_whole)))
            except (
                TextScoreError,
                CandidateNormalizationError,
                ScoreParseError,
                ProtocolDefectError,
                MusicXmlError,
                ValueError,
            ):
                d_norm = 1.0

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


def _check_checkpoint_budget(
    params: Sequence[Any], cfg: Mapping[str, Any]
) -> None:
    max_ckpt_raw = cfg.get("max_checkpoint_bytes")
    if max_ckpt_raw is None:
        return
    est_bytes = (
        2 * sum(int(p.numel()) * int(p.element_size()) for p in params)
        + 131_072
    )
    if est_bytes > int(max_ckpt_raw):
        msg = (
            f"estimated best+last checkpoint bytes ({est_bytes}) exceed "
            f"remaining per-run write allowance ({int(max_ckpt_raw)})"
        )
        raise RuntimeError(msg)


def _run_w8_train_flywheel(  # noqa: C901, PLR0912, PLR0915
    cfg: Mapping[str, Any],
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
    synth_root = synth_dir.parent
    synth_train = load_packaged_crop_manifest(synth_dir / "synth_train")
    synth_val = load_packaged_crop_manifest(synth_dir / "synth_val")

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
        _check_checkpoint_budget(trainable, cfg)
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
                    model.save_pretrained(
                        best_dir,
                        safe_serialization=True,
                        save_embedding_layers=False,
                    )
            running_loss = 0.0
            accum = 0
        model.save_pretrained(
            last_dir, safe_serialization=True, save_embedding_layers=False
        )
        if not best_dir.exists():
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
        _check_checkpoint_budget(list(model.parameters()), cfg)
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
                    st_save(
                        {
                            k: v.contiguous()
                            for k, v in model.state_dict().items()
                        },
                        str(best_dir / "model.safetensors"),
                    )
                    (best_dir / "arm_b_config.json").write_text(
                        json.dumps(meta_cfg, indent=2) + "\n", encoding="utf-8"
                    )
            running_loss = 0.0
            accum = 0
        st_save(
            {k: v.contiguous() for k, v in model.state_dict().items()},
            str(last_dir / "model.safetensors"),
        )
        (last_dir / "arm_b_config.json").write_text(
            json.dumps(meta_cfg, indent=2) + "\n", encoding="utf-8"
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
    (out_dir / "train_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def _sample_arm_a_group(  # noqa: C901, PLR0913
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
    pad_id = (
        tok.pad_token_id
        if getattr(tok, "pad_token_id", None) is not None
        else int(tok.eos_token_id)
    )
    eos_raw = getattr(model.generation_config, "eos_token_id", None)
    if isinstance(eos_raw, list):
        eos_list = [int(x) for x in eos_raw]
    elif eos_raw is not None:
        eos_list = [int(eos_raw)]
    else:
        eos_list = [int(tok.eos_token_id)]
    eos_set = set(eos_list)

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
        step_logits = logits[0, p_len - 1 : p_len - 1 + len(gen_ids), :].float()
        log_probs = torch.nn.functional.log_softmax(step_logits, dim=-1)
        return log_probs.gather(-1, g_tensor[0].unsqueeze(-1)).squeeze(-1)


def _run_w8_grpo_probe_and_train(  # noqa: C901, PLR0912, PLR0915
    cfg: Mapping[str, Any],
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
    synth_root = synth_dir.parent
    synth_train = load_packaged_crop_manifest(synth_dir / "synth_train")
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
            compute_verifiable_system_reward(
                txt,
                tgt,
                expected_page_system=(coords[0], coords[1]),
                clean_eos=clean_eos,
            )["reward"]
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
    (out_dir / "variance_probe.json").write_text(
        json.dumps(probe_report, indent=2) + "\n", encoding="utf-8"
    )
    if var_frac < min_var_frac or max_rl_steps <= 0:
        early_summary: dict[str, object] = {
            "schema": "omr-w8-grpo-summary-v1",
            "status": (
                "skipped_low_variance"
                if var_frac < min_var_frac
                else "probe_only"
            ),
            "variance_probe": probe_report,
            "rl_steps_completed": 0,
        }
        (out_dir / "grpo_summary.json").write_text(
            json.dumps(early_summary, indent=2) + "\n", encoding="utf-8"
        )
        return early_summary

    trainable = [p for p in model.parameters() if p.requires_grad]
    _check_checkpoint_budget(trainable, cfg)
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
            compute_verifiable_system_reward(
                txt,
                tgt,
                expected_page_system=(coords[0], coords[1]),
                clean_eos=eos,
            )["reward"]
            for _, txt, eos in valid_samples
        ]
        std_r = float(np.std(rews))
        if std_r <= 1e-6:  # noqa: PLR2004
            # DAPO dynamic sampling: skip zero-variance group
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
    # Re-save clean single-adapter directories without auxiliary sft_ref subdir
    shutil_mod = import_module("shutil")
    for d in (best_dir, last_dir):
        shutil_mod.rmtree(d / "sft_ref", ignore_errors=True)
    model.save_pretrained(
        last_dir, safe_serialization=True, save_embedding_layers=False
    )
    if not best_dir.exists():
        model.save_pretrained(
            best_dir, safe_serialization=True, save_embedding_layers=False
        )
    shutil_mod.rmtree(best_dir / "sft_ref", ignore_errors=True)
    shutil_mod.rmtree(last_dir / "sft_ref", ignore_errors=True)

    summary: dict[str, object] = {
        "schema": "omr-w8-grpo-summary-v1",
        "status": "completed",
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
    (out_dir / "grpo_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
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

    def _log_progress(idx: int) -> None:
        sys.stderr.write(f"w8_worker:{mode}:progress={idx}\n")
        sys.stderr.flush()

    if mode == "train-flywheel":
        res = _run_w8_train_flywheel(cfg, on_heartbeat=_log_progress)
    elif mode == "benchmark-reward":
        res = run_reward_benchmark_100(cfg)
    elif mode == "grpo-probe-and-train":
        res = _run_w8_grpo_probe_and_train(cfg, on_heartbeat=_log_progress)
    else:
        msg = f"unknown W8 worker mode: {mode!r}"
        raise ValueError(msg)

    out_json.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(res, indent=2, sort_keys=True) + "\n").encode("utf-8")
    max_bytes_raw = cfg.get("max_output_bytes")
    if max_bytes_raw is not None and len(payload) > int(max_bytes_raw):
        msg = f"W8 worker output ({len(payload)} B) exceeds write allowance"
        raise RuntimeError(msg)
    tmp_out = out_json.with_name(f".{out_json.name}.{os.getpid()}.tmp")
    with tmp_out.open("wb") as fp:
        fp.write(payload)
        fp.flush()
        os.fsync(fp.fileno())
    tmp_out.replace(out_json)

    torch = import_module("torch")
    if torch.cuda.is_available():
        torch.cuda.synchronize()
        torch.cuda.empty_cache()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
