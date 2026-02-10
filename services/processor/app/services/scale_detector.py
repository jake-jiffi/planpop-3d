"""Scale detection from floor plan lines and page dimensions.

Attempts to identify a scale bar or known dimension annotation in the
floor plan and estimate the pixels-per-millimetre ratio.
"""

from __future__ import annotations

import logging
import math
from collections import Counter

from app.models.schemas import LineSegment, ScaleConfidence, ScaleInfo

logger = logging.getLogger(__name__)

# Common Australian floor plan scales (ratio of real mm to drawing mm)
COMMON_SCALES = [50, 100, 200, 500]

# Standard A-series paper widths in mm
A_PAPER_WIDTHS_MM = {
    "A4": 297,
    "A3": 420,
    "A2": 594,
    "A1": 841,
    "A0": 1189,
}

# Typical room dimensions in mm that might help detect scale
TYPICAL_ROOM_DIMS_MM = [
    2400,   # bathroom width
    3000,   # small bedroom
    3600,   # standard bedroom
    4000,   # living room width
    5000,   # large room
    6000,   # large living area
]


def detect_scale(
    lines: list[LineSegment],
    page_width: float,
    page_height: float,
) -> ScaleInfo:
    """Attempt to detect the scale of a floor plan.

    Uses multiple heuristics:
    1. Look for a scale bar pattern (short horizontal lines with tick marks).
    2. Estimate from page size and common architectural scales.
    3. Fall back to a low-confidence guess based on typical room sizes.

    Args:
        lines: Extracted line segments from the floor plan.
        page_width: Width of the page/image in pixels or PDF units.
        page_height: Height of the page/image in pixels or PDF units.

    Returns:
        ScaleInfo with detected pixels_per_mm and confidence level.
    """
    # Try scale bar detection first
    scale_bar = _detect_scale_bar(lines)
    if scale_bar is not None:
        return scale_bar

    # Try page-size-based estimation (works well for PDF where units are points)
    page_estimate = _estimate_from_page_size(page_width, page_height)
    if page_estimate is not None:
        return page_estimate

    # Fall back to line-length heuristic
    return _estimate_from_line_lengths(lines, page_width, page_height)


def _detect_scale_bar(lines: list[LineSegment]) -> ScaleInfo | None:
    """Look for a scale bar pattern: a horizontal line near the bottom of the
    drawing with short perpendicular tick marks at its ends.

    Returns ScaleInfo if a probable scale bar is found, otherwise None.
    """
    if len(lines) < 3:
        return None

    # Find short horizontal lines (potential scale bars)
    horizontal_lines: list[LineSegment] = []
    for seg in lines:
        dx = abs(seg.x2 - seg.x1)
        dy = abs(seg.y2 - seg.y1)
        length = math.hypot(dx, dy)

        # Scale bars are typically horizontal and medium length
        if dy < dx * 0.05 and 20 < length < 300:
            horizontal_lines.append(seg)

    if not horizontal_lines:
        return None

    # Look for lines with tick marks at endpoints (short vertical lines nearby)
    vertical_lines: list[LineSegment] = []
    for seg in lines:
        dx = abs(seg.x2 - seg.x1)
        dy = abs(seg.y2 - seg.y1)
        length = math.hypot(dx, dy)

        if dx < dy * 0.1 and 3 < length < 30:
            vertical_lines.append(seg)

    if len(vertical_lines) < 2:
        return None

    # Check if any horizontal line has vertical ticks at both ends
    for hline in horizontal_lines:
        h_x_min = min(hline.x1, hline.x2)
        h_x_max = max(hline.x1, hline.x2)
        h_y = (hline.y1 + hline.y2) / 2

        left_tick = False
        right_tick = False

        for vline in vertical_lines:
            v_x = (vline.x1 + vline.x2) / 2
            v_y = (vline.y1 + vline.y2) / 2

            # Check proximity to left end
            if abs(v_x - h_x_min) < 5 and abs(v_y - h_y) < 15:
                left_tick = True

            # Check proximity to right end
            if abs(v_x - h_x_max) < 5 and abs(v_y - h_y) < 15:
                right_tick = True

        if left_tick and right_tick:
            bar_length = h_x_max - h_x_min
            # Assume the scale bar represents 1 metre (1000mm) which is common
            pixels_per_mm = bar_length / 1000.0
            logger.info(
                "Scale bar detected: %.1f pixels, estimated %.4f px/mm",
                bar_length,
                pixels_per_mm,
            )
            return ScaleInfo(
                pixels_per_mm=pixels_per_mm,
                confidence=ScaleConfidence.MEDIUM,
                detected_reference="Scale bar detected (assumed 1m)",
            )

    return None


def _estimate_from_page_size(
    page_width: float,
    page_height: float,
) -> ScaleInfo | None:
    """Estimate scale from PDF page dimensions (in points, 72 per inch).

    If the page size matches a standard A-series paper, assume a common
    architectural scale.
    """
    # PDF points to mm: 1 point = 0.3528 mm
    POINTS_PER_MM = 72.0 / 25.4

    width_mm = page_width / POINTS_PER_MM
    height_mm = page_height / POINTS_PER_MM

    # Check against standard paper sizes (allow 5% tolerance)
    for paper, paper_width in A_PAPER_WIDTHS_MM.items():
        for dim in [width_mm, height_mm]:
            ratio = dim / paper_width
            if 0.95 <= ratio <= 1.05:
                # Page matches this paper size
                # Common scales for this paper size
                if paper in ("A3", "A4"):
                    likely_scale = 100  # 1:100 is most common on A3/A4
                elif paper in ("A1", "A2"):
                    likely_scale = 50  # 1:50 is common on larger paper
                else:
                    likely_scale = 100

                pixels_per_mm = POINTS_PER_MM / likely_scale
                logger.info(
                    "Page matches %s paper, estimated scale 1:%d (%.4f px/mm)",
                    paper,
                    likely_scale,
                    pixels_per_mm,
                )
                return ScaleInfo(
                    pixels_per_mm=pixels_per_mm,
                    confidence=ScaleConfidence.LOW,
                    detected_reference=f"Page matches {paper} paper, assumed 1:{likely_scale}",
                )

    return None


def _estimate_from_line_lengths(
    lines: list[LineSegment],
    page_width: float,
    page_height: float,
) -> ScaleInfo:
    """Fall-back estimation based on clustering line lengths against typical room dimensions."""
    if not lines:
        return ScaleInfo(
            pixels_per_mm=None,
            confidence=ScaleConfidence.LOW,
            detected_reference="No lines detected; scale unknown",
        )

    # Compute lengths
    lengths = []
    for seg in lines:
        length = math.hypot(seg.x2 - seg.x1, seg.y2 - seg.y1)
        if length > 10:
            lengths.append(length)

    if not lengths:
        return ScaleInfo(
            pixels_per_mm=None,
            confidence=ScaleConfidence.LOW,
            detected_reference="No significant lines; scale unknown",
        )

    # Find the most common "long" line lengths (likely room dimensions)
    # Bucket lengths to nearest 10
    bucketed = [round(l / 10) * 10 for l in lengths if l > 50]
    if not bucketed:
        return ScaleInfo(
            pixels_per_mm=None,
            confidence=ScaleConfidence.LOW,
            detected_reference="Lines too short for scale estimation",
        )

    counter = Counter(bucketed)
    most_common_length = counter.most_common(1)[0][0]

    # Try to match against typical room dimensions
    best_scale: float | None = None
    best_room: float | None = None
    best_diff = float("inf")

    for room_mm in TYPICAL_ROOM_DIMS_MM:
        for scale in COMMON_SCALES:
            expected_px = room_mm / scale  # How many drawing units this room would be at this scale
            # For images, assume ~150 DPI scans => ~5.9 px/mm on paper
            # So expected_px in image pixels = room_mm / scale * 5.9
            # But since we don't know DPI, just check raw ratio
            ratio = most_common_length / (room_mm / scale) if room_mm / scale > 0 else 0
            # ratio should be close to the DPI factor, typically 2-10 for images
            if 0.5 < ratio < 20:
                diff = abs(ratio - round(ratio))
                if diff < best_diff:
                    best_diff = diff
                    best_scale = most_common_length / room_mm
                    best_room = room_mm

    if best_scale is not None and best_room is not None:
        return ScaleInfo(
            pixels_per_mm=best_scale,
            confidence=ScaleConfidence.LOW,
            detected_reference=f"Heuristic match: common length ~{most_common_length:.0f}px may correspond to {best_room:.0f}mm",
        )

    return ScaleInfo(
        pixels_per_mm=None,
        confidence=ScaleConfidence.LOW,
        detected_reference="Could not determine scale automatically",
    )
