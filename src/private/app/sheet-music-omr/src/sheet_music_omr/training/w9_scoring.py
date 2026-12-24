"""Score a saved candidate in W8 compatibility mode, without a model.

The caller authenticates the blind inputs, ordered crops, saved bytes and
fold-excluded calibrators. It must retain the blind commitment outside this
module and compare both passes with the historical freeze before Reveal.
All objects below are private. This module has no access to run directories.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from typing import TYPE_CHECKING

from sheet_music_omr.evaluation import stats
from sheet_music_omr.evaluation.cli import _piece_table_from_score
from sheet_music_omr.evaluation.scorer import score_prediction
from sheet_music_omr.training.asset_locks import TRAINDEV_GOLD_IDS
from sheet_music_omr.training.copista_per_system import (
    _oracle_partition,
    partition_oracle_systems,
)
from sheet_music_omr.training.decoding import TRAINDEV_FOLDS_4
from sheet_music_omr.training.saved_systems import read_selected_systems
from sheet_music_omr.training.w7_runner import (
    FROZEN_W6_ARMB_OOF_CALIBRATORS,
    _apply_oof_calibrator,
    combine_two_reader_blind_measures,
    rank_blind_draft_windowed,
    system_results_to_segmented_assembly,
)
from sheet_music_omr.training.w8_runner import (
    _build_clean_primary_blind_for_routing,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from sheet_music_omr.evaluation.scorer import PredictionScore
    from sheet_music_omr.evaluation.xml_merge import SystemCropAssemblyResult
    from sheet_music_omr.training.copista_per_system import OracleSystem
    from sheet_music_omr.training.decoding import Calibrator, SystemDecodeResult
    from sheet_music_omr.training.saved_systems import Coordinate

type Box = tuple[float, float, float, float]
type Risks = tuple[stats.BlindDraftMeasure, ...]
_PRIMARY = "arma_resumed"
_COMPLEMENT = "armb_resumed"
_ROUTED = "multi_routed_arma_then_armb"
_UNION = "multi_union_max_risk"
_BUDGETS = {"at_10pct": 10, "at_20pct": 5}
_FOLDS = {gid: f.fold for f in TRAINDEV_FOLDS_4 for gid in f.piece_ids}


@dataclass(frozen=True, slots=True, repr=False)
class BlindPiece:
    """Draft and ordered page/box pairs, including pages without detections."""

    gold_id: str
    draft_xml: str
    pages: tuple[tuple[int, tuple[Box, ...]], ...]

    def __post_init__(self) -> None:
        """Check blind geometry without consulting a reference partition."""
        if self.gold_id not in _FOLDS or not self.pages or not self.draft_xml:
            msg = "Incomplete blind input"
            raise ValueError(msg)
        previous = 0
        for page, boxes in self.pages:
            if type(page) is not int or page <= previous:
                msg = "Invalid blind page order"
                raise ValueError(msg)
            previous = page
            for box in boxes:
                x0, y0, x1, y1 = box
                if not (
                    all(
                        type(v) in (float, int) and math.isfinite(v)
                        for v in box
                    )
                    and 0 <= x0 < x1
                    and 0 <= y0 < y1
                ):
                    msg = "Invalid blind crop box"
                    raise ValueError(msg)

    @property
    def coordinates(self) -> tuple[Coordinate, ...]:
        """Use one-based system numbers local to each page."""
        return tuple(
            (page, i)
            for page, boxes in self.pages
            for i, _ in enumerate(boxes, 1)
        )


@dataclass(frozen=True, slots=True, repr=False)
class BlindReader:
    """Keep the assembly and its draft alignment separate from routing."""

    assembly: SystemCropAssemblyResult
    raw_scores: tuple[float, ...]
    locations: tuple[tuple[int, int, int], ...]
    calibrator: Calibrator
    calibrated_confidences: tuple[float, ...]
    against_draft: PredictionScore
    risks: Risks
    aligned: frozenset[int]


@dataclass(frozen=True, slots=True, repr=False)
class BlindReading:
    """One piece before Reveal. The two combined policies only rank flags."""

    piece: BlindPiece
    fold: int
    primary: BlindReader
    complement: BlindReader
    routed: Risks
    union: Risks


@dataclass(frozen=True, slots=True, repr=False)
class Commitment:
    """The exact W8 flag-file bytes and a separate binding of observations."""

    flags: bytes
    observations_sha256: str


def _ordered_set(value: object) -> list[object]:
    if isinstance(value, frozenset):
        return sorted(value)
    msg = "Unexpected value in blind observation"
    raise TypeError(msg)


def _canonical(payload: object) -> bytes:
    text = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=_ordered_set,
        allow_nan=False,
    )
    return (text + "\n").encode()


def _freeze_flags(readings: Sequence[BlindReading]) -> bytes:
    by_policy: dict[str, dict[str, list[tuple[str, int]]]] = {
        name: {budget: [] for budget in _BUDGETS}
        for name in (_PRIMARY, _COMPLEMENT, _ROUTED, _UNION)
    }
    for fold in TRAINDEV_FOLDS_4:
        policies: dict[str, list[stats.BlindDraftMeasure]] = {
            name: [] for name in by_policy
        }
        for item in readings:
            if item.fold != fold.fold:
                continue
            measures = {
                _PRIMARY: item.primary.risks,
                _COMPLEMENT: item.complement.risks,
                _ROUTED: item.routed,
                _UNION: item.union,
            }
            count = item.primary.against_draft.ref_measure_count
            for name, risks in measures.items():
                if len(risks) != count or any(
                    m.gold_id != item.piece.gold_id or m.draft_ordinal != i
                    for i, m in enumerate(risks, 1)
                ):
                    msg = "Incomplete blind draft addresses"
                    raise ValueError(msg)
                policies[name].extend(risks)
        for name, rows in policies.items():
            rows.sort(key=lambda row: row.sort_key)
            for budget, divisor in _BUDGETS.items():
                by_policy[name][budget].extend(
                    (m.gold_id, m.draft_ordinal)
                    for m in rows[: len(rows) // divisor]
                )
    for budgets in by_policy.values():
        for flags in budgets.values():
            flags.sort()
    return _canonical(by_policy)


@dataclass(frozen=True, slots=True, repr=False)
class FrozenCandidate:
    """Bind the export and each observation, not just flag counts."""

    raw_sha256: str
    readings: tuple[BlindReading, ...]

    def commitment(self) -> Commitment:
        """Recompute from the current state, including nested assembly maps."""
        if [r.piece.gold_id for r in self.readings] != sorted(_FOLDS) or any(
            r.fold != _FOLDS[r.piece.gold_id] for r in self.readings
        ):
            msg = "Missing, reordered or reassigned blind piece"
            raise ValueError(msg)
        digest = sha256(self.raw_sha256.encode("ascii"))
        for r in self.readings:
            # JSON object keys cannot distinguish integer slots from strings.
            # A string key would silently miss W5's review-hole lookup.
            for reader in (r.primary, r.complement):
                asm = reader.assembly
                for mapping in (
                    asm.review_slots_by_crop,
                    asm.crop_total_bars,
                    asm.error_reasons,
                ):
                    if any(type(k) is not int for k in mapping):
                        msg = "Expected integer assembly slots"
                        raise ValueError(msg)
            digest.update(_canonical(asdict(r)))
        return Commitment(_freeze_flags(self.readings), digest.hexdigest())


def _observe(
    piece: BlindPiece,
    systems: Sequence[SystemDecodeResult],
    calibrator: Calibrator,
    *,
    primary: bool,
) -> BlindReader:
    assembly, scores, locations = system_results_to_segmented_assembly(
        piece.coordinates, systems, allow_review_markers=primary
    )
    calibrated = _apply_oof_calibrator(assembly, calibrator)
    comparison, risks, aligned = rank_blind_draft_windowed(
        piece.gold_id,
        calibrated,
        blind_coords=piece.coordinates,
        draft_xml=piece.draft_xml,
        include_layer1_disagreements=primary,
    )
    return BlindReader(
        assembly,
        tuple(scores),
        tuple(sorted((i, j, k) for (i, j), k in locations.items())),
        calibrator,
        calibrated.pred_measure_raw_conf,
        comparison,
        tuple(risks),
        frozenset(aligned),
    )


def _read_blind(
    piece: BlindPiece,
    primary: Sequence[SystemDecodeResult],
    complement: Sequence[SystemDecodeResult],
    calibrator: Calibrator,
) -> BlindReading:
    gid = piece.gold_id
    fold = _FOLDS[gid]
    a = _observe(piece, primary, calibrator, primary=True)
    b = _observe(
        piece, complement, FROZEN_W6_ARMB_OOF_CALIBRATORS[fold], primary=False
    )
    clean, aligned = _build_clean_primary_blind_for_routing(
        {gid: primary},
        salvage_assemblies={gid: a.assembly},
        coords_by_gid={gid: piece.coordinates},
        draft_xml_by_gid={gid: piece.draft_xml},
        cal_by_gid={gid: calibrator},
        salvage_blind_measures=a.risks,
        salvage_aligned={gid: set(a.aligned)},
    )
    routed, union = combine_two_reader_blind_measures(
        clean,
        b.risks,
        primary_aligned=aligned,
        complement_aligned={gid: set(b.aligned)},
    )
    return BlindReading(piece, fold, a, b, tuple(routed), tuple(union))


def freeze_w8_compatible(
    raw: bytes,
    *,
    expected_sha256: str,
    pieces: Sequence[BlindPiece],
    primary_by_excluded_fold: Mapping[int, Calibrator],
    on_piece: Callable[[], None] | None = None,
) -> FrozenCandidate:
    """Read both exports and rank the fixed draft without a reference input.

    Supply only verified W8-0 coefficients, not the discrepancy rows, report
    or output calibration. The callback records completed work, not elapsed
    time. Retain the returned candidate's commitment before any comparison.
    """
    by_id = {p.gold_id: p for p in pieces}
    if by_id.keys() != TRAINDEV_GOLD_IDS or len(by_id) != len(pieces):
        msg = "Expected the complete blind piece roster once"
        raise ValueError(msg)
    by_fold = dict(primary_by_excluded_fold)
    if by_fold.keys() != set(_FOLDS.values()) or any(
        type(f) is not int or c.method != "platt" for f, c in by_fold.items()
    ):
        msg = "Expected the four excluded-fold Platt maps"
        raise ValueError(msg)
    arms = read_selected_systems(
        raw,
        expected_sha256=expected_sha256,
        coordinates={k: p.coordinates for k, p in by_id.items()},
    )
    readings = []
    for gid, piece in sorted(by_id.items()):
        readings.append(
            _read_blind(
                piece,
                arms[_PRIMARY][gid],
                arms[_COMPLEMENT][gid],
                by_fold[_FOLDS[gid]],
            )
        )
        if on_piece is not None:
            on_piece()
    return FrozenCandidate(expected_sha256, tuple(readings))


@dataclass(frozen=True, slots=True, repr=False)
class Reference:
    """One verified reference supplied by the controller only after Reveal."""

    metadata: Mapping[str, object]
    accepted_xml: str


@dataclass(frozen=True, slots=True, repr=False)
class PieceScore:
    """Exact W2 alignment and tables, retaining forced failures and masks."""

    score: PredictionScore
    all_measures: stats.PieceMeasureTable
    converged: stats.PieceMeasureTable
    allowed: dict[int, frozenset[int]]
    forbidden: frozenset[int]


@dataclass(frozen=True, slots=True, repr=False)
class ScoredPiece:
    """The draft and each independent reading against the same reference."""

    draft: PieceScore
    primary: PieceScore
    complement: PieceScore


def _tables(
    ref: Reference,
    score: PredictionScore,
    allowed: dict[int, frozenset[int]],
    forbidden: frozenset[int],
) -> PieceScore:
    if score.ref_measure_count != ref.metadata["measure_count"]:
        msg = "Reference measure count mismatch"
        raise ValueError(msg)

    def table(*, converged: bool) -> stats.PieceMeasureTable:
        t = _piece_table_from_score(
            ref.metadata, score, l1_converged_only=converged
        )
        return replace(
            t,
            layer1_errors=tuple(
                frozenset(stats.LAYER1_CATEGORIES) if i in forbidden else errors
                for i, errors in enumerate(t.layer1_errors, 1)
            ),
        )

    return PieceScore(
        score, table(converged=False), table(converged=True), allowed, forbidden
    )


def _score_reader(
    piece: BlindPiece,
    reader: BlindReader,
    ref: Reference,
    partition: Mapping[int, Sequence[OracleSystem]],
) -> PieceScore:
    # W5 uses a zero-based crop slot across pages, not the page-local system.
    slots = iter(range(len(piece.coordinates)))
    boxes = {
        page: [(next(slots), (*box, 2)) for box in page_boxes]
        for page, page_boxes in piece.pages
    }
    allowed, forbidden, _ = partition_oracle_systems(
        boxes, partition, reader.assembly
    )
    score = score_prediction(
        reader.assembly.xml_text,
        ref.accepted_xml,
        forbidden_ref_ordinals=forbidden,
        allowed_ref_ordinals_by_cand=allowed,
    )
    return _tables(ref, score, allowed, forbidden)


def score_frozen_candidate(
    candidate: FrozenCandidate,
    *,
    expected: Commitment,
    reveal: Callable[[str], Reference],
    on_piece: Callable[[], None] | None = None,
) -> dict[str, ScoredPiece]:
    """Score after the controller has matched both independent blind passes.

    Check the retained binding before asking for any reference. No scores
    return on incomplete support or a subsequent change to blind evidence.
    """
    if candidate.commitment() != expected:
        msg = "Blind commitment mismatch before Reveal"
        raise ValueError(msg)
    result: dict[str, ScoredPiece] = {}
    for reading in candidate.readings:
        piece = reading.piece
        original = reveal(piece.gold_id)
        # Apply W8's defaults on a copy, not on the authenticated manifest.
        meta = dict(original.metadata)
        meta.setdefault("split", "TRAIN_DEV")
        meta.setdefault("book_cohort", "book1")
        ref = replace(original, metadata=meta)
        if meta["gold_id"] != piece.gold_id or meta["split"] != "TRAIN_DEV":
            msg = "Unexpected reference binding"
            raise ValueError(msg)
        partition = _oracle_partition(ref.metadata, {p for p, _ in piece.pages})
        draft = score_prediction(piece.draft_xml, ref.accepted_xml)
        if (
            not draft.parse_valid
            or draft.cand_measure_count
            != reading.primary.against_draft.ref_measure_count
        ):
            msg = "Draft measure coverage changed at Reveal"
            raise ValueError(msg)
        result[piece.gold_id] = ScoredPiece(
            _tables(ref, draft, {}, frozenset()),
            _score_reader(piece, reading.primary, ref, partition),
            _score_reader(piece, reading.complement, ref, partition),
        )
        if on_piece is not None:
            on_piece()
    if candidate.commitment() != expected:
        msg = "Blind commitment changed during scoring"
        raise ValueError(msg)
    return result
