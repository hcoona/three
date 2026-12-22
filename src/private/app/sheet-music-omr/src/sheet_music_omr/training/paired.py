"""Prepare whole, within-Verovio clean/scan candidates, not a training split.

The caller owns the authorized source roster, work assignment, injection log,
renderer environment and disposition. No output from a partly checked score
is usable. A mechanical pass is not permission to fit or a visibility verdict
on symbols outside the measured ink.
"""

from __future__ import annotations

import hashlib
import io
import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal

from PIL import Image

from sheet_music_omr.assembly import AssemblyStatus, assemble
from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.musicxml_reverse import from_musicxml
from sheet_music_omr.review import review_markers
from sheet_music_omr.synthetic import degrade, ink, note_checks, renderers
from sheet_music_omr.synthetic.degrade import PairedScanKey
from sheet_music_omr.synthetic.fingering_ink import FingeringProbe
from sheet_music_omr.synthetic.renderers import RenderRejected
from sheet_music_omr.training import packaging
from sheet_music_omr.training.decoding import build_system_prompt_state
from sheet_music_omr.training.slice_b_runner import (
    _estimate_page_staff_space_blind,
    _resample_blind_crop_14px,
)
from sheet_music_omr.writer import write_document

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from sheet_music_omr.model import AssembledScore, SystemDocument
    from sheet_music_omr.synthetic.degrade import Displacement, PixelBox
    from sheet_music_omr.synthetic.injector import InjectionResult
    from sheet_music_omr.synthetic.ink import InkTrace
    from sheet_music_omr.training.decoding import SystemPromptState


type _Side = Literal["clean", "scan"]
type _Stage = Literal["page", "crop", "processor"]


@dataclass(frozen=True, slots=True, repr=False)
class FingeringRejection:
    """Private shape failure on a particular page, system and image layer."""

    key: PairedScanKey
    system: int
    view: _Side
    stage: _Stage
    digit: ink.DigitRejection


def _reporter(
    sink: Callable[[FingeringRejection], None] | None,
    key: PairedScanKey,
    system: int,
    view: _Side,
    stage: _Stage,
) -> Callable[[ink.DigitRejection], None] | None:
    if sink is None:
        return None

    def report(digit: ink.DigitRejection) -> None:
        sink(FingeringRejection(key, system, view, stage, digit))

    return report


@dataclass(frozen=True, slots=True)
class SystemView:
    """A normalized PNG and its geometry on the physical view of the page."""

    png: bytes
    box: PixelBox
    measure_boxes: tuple[PixelBox, ...]
    spacing: float
    displacement: Displacement
    page_sha256: str


@dataclass(frozen=True, slots=True)
class SystemPair:
    """One answer, in physical order, with two images and shared provenance."""

    key: PairedScanKey
    xml_sha256: str
    system_index: int
    expected_systems: int
    source_measure_ordinals: tuple[int, int]
    prompt: SystemPromptState
    target_text_v2: str
    traces: tuple[InkTrace, ...]
    clean: SystemView
    scan: SystemView
    fingerings: FingeringProbe | None = None

    @property
    def category_supervision_mask(self) -> dict[str, bool]:
        """Retain the rendering engine's original mask on both sides."""
        return packaging.category_supervision_mask("verovio")

    def check_processor_images(
        self,
        clean: Image.Image,
        scan: Image.Image,
        *,
        on_digit_rejected: Callable[[FingeringRejection], None] | None = None,
    ) -> None:
        """Check ink on full-frame reconstructions of both processor inputs.

        The caller must bind the actual tensors and verify that preprocessing
        was a whole-frame resize, without padding or further crops. The
        optional private failure sink applies only to this call.
        """
        frames: tuple[tuple[_Side, Image.Image, SystemView], ...] = (
            ("clean", clean, self.clean),
            ("scan", scan, self.scan),
        )
        for side, image, view in frames:
            ink.check_ink(
                self.traces,
                image,
                view.box,
                view.displacement,
                fingerings=self.fingerings,
                on_digit_rejected=_reporter(
                    on_digit_rejected,
                    self.key,
                    self.prompt.page_system_tuple[1],
                    side,
                    "processor",
                ),
            )


def _check_source(variant: InjectionResult) -> None:
    if (
        review_markers(variant.score)
        or write_document(variant.score) != variant.canonical_v2
        or write_document(from_musicxml(variant.musicxml, training_voices=True))
        != variant.canonical_v2
    ):
        msg = "Post-injection notation does not supply one exact answer"
        raise RenderRejected(msg)
    if (
        packaging.choose_engine_for_score(variant.score, variant.musicxml)
        != "verovio"
    ):
        msg = "Source requires a different rendering engine"
        raise RenderRejected(msg)


def _starts(
    result: renderers.RenderResult, count: int
) -> tuple[SystemStart, ...]:
    starts = []
    ordinal = 1
    for page_no, page in enumerate(result.pages, 1):
        g = page.geometry
        first = ordinal
        if not g.systems:
            msg = "Blank renderer page"
            raise RenderRejected(msg)
        for sy, system in enumerate(g.systems, 1):
            if (
                (system.page, system.system) != (page_no, sy)
                or system.first_ordinal != ordinal
                or not ordinal <= system.last_ordinal <= count
                or not math.isfinite(system.staff_space_px)
                or system.staff_space_px <= 0
            ):
                msg = "Invalid native system sequence"
                raise RenderRejected(msg)
            starts.append(SystemStart(ordinal - 1, page_no, sy))
            ordinal = system.last_ordinal + 1
        if [m.ordinal for m in g.measures] != list(range(first, ordinal)):
            msg = "Native measure coverage differs from the printed systems"
            raise RenderRejected(msg)
    if ordinal != count + 1 or not starts:
        msg = "Incomplete rendering"
        raise RenderRejected(msg)
    return tuple(starts)


def _targets(
    source: AssembledScore, result: renderers.RenderResult
) -> tuple[SystemDocument, ...]:
    docs = split_score(source, _starts(result, len(source.blocks)))
    rebuilt = assemble(docs, title=source.title, composer=source.composer)
    if (
        rebuilt.status is not AssemblyStatus.SUCCESS
        or rebuilt.text != write_document(source)
        or tuple(map(write_document, docs)) != result.system_texts
    ):
        msg = (
            "Native system labels differ from the complete post-injection score"
        )
        raise RenderRejected(msg)
    mask = packaging.category_supervision_mask(result.engine)
    if any(
        not mask[c]
        for doc in docs
        for c in packaging._present_categories(doc)  # noqa: SLF001
    ):
        msg = "Unsupported supervision"
        raise RenderRejected(msg)
    return docs


def _boxes(
    page: renderers.RenderedPage, field: Displacement
) -> tuple[tuple[PixelBox, ...], tuple[PixelBox, ...]]:
    def project(box: degrade.Box) -> PixelBox:
        return degrade._warp_box(box, field)  # noqa: SLF001

    return (
        tuple(project(s.box) for s in page.geometry.systems),
        tuple(project(m.box) for m in page.geometry.measures),
    )


def _views(  # noqa: PLR0913
    page: renderers.RenderedPage,
    image: Image.Image,
    field: Displacement,
    boxes: tuple[PixelBox, ...],
    measures: tuple[PixelBox, ...],
    *,
    marks: tuple[tuple[InkTrace, ...], ...],
    fingerings: FingeringProbe | None,
    key: PairedScanKey,
    view: _Side,
    on_digit_rejected: Callable[[FingeringRejection], None] | None,
) -> tuple[SystemView, ...]:
    spacing = _estimate_page_staff_space_blind(image.convert("L"))
    fingerprint = hashlib.sha256(image.tobytes()).hexdigest()
    start = page.geometry.measures[0].ordinal
    result = []
    for system, box, traces in zip(
        page.geometry.systems, boxes, marks, strict=True
    ):
        subset = measures[
            system.first_ordinal - start : system.last_ordinal - start + 1
        ]
        if len(
            subset
        ) != system.last_ordinal - system.first_ordinal + 1 or not all(
            box[0] <= (a + c) / 2 < box[2] and box[1] <= (b + d) / 2 < box[3]
            for a, b, c, d in subset
        ):
            msg = "Measure anchor outside its own crop"
            raise RenderRejected(msg)
        ink.check_ink(
            traces,
            image,
            (0, 0, image.width, image.height),
            field,
            fingerings=fingerings,
            on_digit_rejected=_reporter(
                on_digit_rejected, key, system.system, view, "page"
            ),
        )
        crop = _resample_blind_crop_14px(image, box, spacing)
        ink.check_ink(
            traces,
            crop,
            box,
            field,
            fingerings=fingerings,
            on_digit_rejected=_reporter(
                on_digit_rejected, key, system.system, view, "crop"
            ),
        )
        stream = io.BytesIO()
        crop.save(stream, format="PNG")
        result.append(
            SystemView(
                stream.getvalue(), box, subset, spacing, field, fingerprint
            )
        )
    return tuple(result)


def _crops(
    page: renderers.RenderedPage,
    marks: tuple[tuple[InkTrace, ...], ...],
    key: PairedScanKey,
    fingerings: FingeringProbe | None,
    on_digit_rejected: Callable[[FingeringRejection], None] | None = None,
) -> tuple[tuple[SystemView, ...], tuple[SystemView, ...]]:
    with Image.open(io.BytesIO(page.png), formats=["PNG"]) as im:
        clean = degrade.on_white_paper(im).convert("RGB")
    g = page.geometry
    if clean.size != (g.width, g.height):
        msg = "Native raster size mismatch"
        raise RenderRejected(msg)
    field = degrade.Displacement(g.width, g.height, 0, 0, 0, 0, 0)
    boxes, measures = _boxes(page, field)
    systems = [s.box for s in g.systems]
    if not degrade.verify_warped_overlay(
        clean, clean, systems, boxes, field, reject_shared_ink=True
    ).passed:
        msg = "Clean page overlay rejected"
        raise RenderRejected(msg)
    original = _views(
        page,
        clean,
        field,
        boxes,
        measures,
        marks=marks,
        fingerings=fingerings,
        key=key,
        view="clean",
        on_digit_rejected=on_digit_rejected,
    )
    scan = degrade.apply_paired_scan(
        clean, systems, [m.box for m in g.measures], key=key
    )
    scanned = _views(
        page,
        scan.image,
        scan.displacement,
        scan.system_boxes,
        scan.measure_boxes,
        marks=marks,
        fingerings=fingerings,
        key=key,
        view="scan",
        on_digit_rejected=on_digit_rejected,
    )
    return original, scanned


def prepare_verovio_pairs(  # noqa: PLR0913
    variant: InjectionResult,
    style: renderers.LayoutStyle,
    downloads_dir: Path,
    scratch_root: Path,
    ledger: renderers.RenderGateLedger,
    *,
    text_fonts: Path,
    run_seed: int,
    layout_round: int,
    view: int,
    max_pages: int,
    max_scratch_bytes: int,
    count_rasters: Callable[[int], None] | None = None,
    verify_fingerings: bool = False,
    verify_notes: bool = False,
    on_digit_rejected: Callable[[FingeringRejection], None] | None = None,
) -> tuple[SystemPair, ...]:
    """Render an already authorized variant once, then scan its actual pages.

    Call in the isolated W9c preparation process. The ledger is the native
    symbolic gate, not a count of systems passing downstream ink checks.
    Set verify_fingerings for an additional digit and vertical stack screen
    on both pages, crops and subsequent processor reconstructions.
    With that screen enabled, on_digit_rejected can retain a private
    observation before a shape failure unwinds. It cannot change the verdict
    and is not kept by the returned pairs. Pass a separate sink when checking
    processor reconstructions.
    Set verify_notes to trace written positions, signs and duration cues
    through the same views. Neither option certifies a training example.
    Keep the caller's timing, provenance and rejected-variant records separate.
    """
    key = PairedScanKey(
        run_seed=run_seed,
        canonical_sha256=hashlib.sha256(
            variant.canonical_v2.encode()
        ).hexdigest(),
        layout_round=layout_round,
        page=1,
        view=view,
    )
    key.seeds()
    _check_source(variant)
    probe = FingeringProbe(text_fonts) if verify_fingerings else None
    xml = variant.musicxml.decode()
    staged = renderers.stage_verovio_subprocess(
        xml,
        style,
        downloads_dir,
        scratch_root,
        ledger,
        text_fonts=text_fonts,
        note_controls=verify_notes,
        max_pages=max_pages,
        count_rasters=count_rasters,
        max_scratch_bytes=max_scratch_bytes,
    )
    if isinstance(staged, renderers.RenderResult):
        raise RenderRejected(staged.gate.reason or "Native input rejected")
    expected, ids = renderers._labeled_xml(  # noqa: SLF001
        renderers.encode_layout_breaks(xml, style.layout)
    )
    if staged.encoded != expected or ids != staged.ids or not staged.controls:
        msg = "Missing print controls or changed renderer input"
        raise RenderRejected(msg)
    result = renderers.verify_verovio_outputs(staged, ledger)
    if (
        result.gate.status != "passed"
        or result.gate.category_differences
        or result.engine != "verovio"
    ):
        raise RenderRejected(result.gate.reason or "Native export rejected")
    docs = _targets(variant.score, result)
    measures = ink.measure_index(expected)
    digest = hashlib.sha256(variant.musicxml).hexdigest()
    pairs = []
    prior = None
    for number, (page, (svg, png), control) in enumerate(
        zip(result.pages, staged.rendered, staged.controls, strict=True), 1
    ):
        if png != page.png:
            msg = "Staged and verified rasters differ"
            raise RenderRejected(msg)
        page_key = replace(key, page=number)
        marks = ink.trace_page(measures, svg, page, control)
        if verify_notes:
            marks = note_checks.trace_notes(measures, svg, page, control, marks)
        clean, scan = _crops(page, marks, page_key, probe, on_digit_rejected)
        for original, scanned, traces in zip(clean, scan, marks, strict=True):
            i = len(pairs)
            doc = docs[i]
            pairs.append(
                SystemPair(
                    page_key,
                    digest,
                    i,
                    len(docs),
                    (doc.blocks[0].number, doc.blocks[-1].number),
                    build_system_prompt_state((doc.page, doc.system), prior),
                    write_document(doc),
                    traces,
                    original,
                    scanned,
                    probe,
                )
            )
            prior = doc
    return tuple(pairs)
