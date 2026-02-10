"""Image floor plan parser using CubiCasa5K ML wall segmentation.

Pipeline: Image -> CubiCasa5K model -> Wall mask -> Skeletonize -> HoughLinesP.

The CubiCasa5K model is trained on 5,000 real floor plans and produces
semantic segmentation masks that reliably distinguish walls from text,
furniture, and annotations across diverse floor plan styles.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import skeletonize

from app.models.schemas import LineSegment
from app.services.ml_wall_segmenter import get_wall_mask_ml

logger = logging.getLogger(__name__)


def parse_image(
    path: Path,
    *,
    is_pdf: bool = False,
) -> tuple[list[LineSegment], float, float, np.ndarray]:
    """Extract line segments from an image (or rasterised PDF page).

    Uses CubiCasa5K ML model for wall segmentation, then skeletonizes
    the wall mask and extracts line segments via HoughLinesP.

    Args:
        path: Path to the image or PDF file.
        is_pdf: If True, rasterise the first page of the PDF before processing.

    Returns:
        Tuple of (line_segments, image_width, image_height, wall_mask).
        wall_mask is the binary mask of detected wall regions.
    """
    if is_pdf:
        img = _rasterise_pdf_page(path)
    else:
        img = cv2.imread(str(path))
        if img is None:
            raise ValueError(f"Could not read image file: {path}")

    height, width = img.shape[:2]

    wall_mask = get_wall_mask_ml(img)

    # Skeletonize: reduce wall regions to single-pixel-wide centerlines
    skeleton_bool = skeletonize(wall_mask > 0)
    skeleton = (skeleton_bool.astype(np.uint8)) * 255

    # HoughLinesP on clean skeleton.
    # Lower threshold and minLineLength to capture shorter wall segments.
    # Higher maxLineGap bridges small skeleton breaks at junctions.
    min_line_length = max(10, int(min(width, height) * 0.015))
    hough_lines = cv2.HoughLinesP(
        skeleton,
        rho=1,
        theta=np.pi / 180,
        threshold=15,
        minLineLength=min_line_length,
        maxLineGap=30,
    )

    lines: list[LineSegment] = []
    if hough_lines is not None:
        for line in hough_lines:
            x1, y1, x2, y2 = line[0]
            lines.append(
                LineSegment(
                    x1=float(x1),
                    y1=float(y1),
                    x2=float(x2),
                    y2=float(y2),
                )
            )

    logger.info("Extracted %d line segments from skeleton", len(lines))
    return lines, float(width), float(height), wall_mask


def _extract_lines_from_mask(
    wall_mask: np.ndarray,
    height: int,
    width: int,
) -> list[LineSegment]:
    """Extract line segments from a binary wall mask.

    Uses skeletonization and HoughLinesP to find wall centerlines.

    Args:
        wall_mask: Binary mask (uint8, 0 or 255) where 255 = wall pixel
        height: Image height in pixels
        width: Image width in pixels

    Returns:
        List of LineSegment objects representing wall centerlines
    """
    # Skeletonize: reduce wall regions to single-pixel-wide centerlines
    skeleton_bool = skeletonize(wall_mask > 0)
    skeleton = (skeleton_bool.astype(np.uint8)) * 255

    # HoughLinesP on clean skeleton
    min_line_length = max(10, int(min(width, height) * 0.015))
    hough_lines = cv2.HoughLinesP(
        skeleton,
        rho=1,
        theta=np.pi / 180,
        threshold=15,
        minLineLength=min_line_length,
        maxLineGap=30,
    )

    lines: list[LineSegment] = []
    if hough_lines is not None:
        for line in hough_lines:
            x1, y1, x2, y2 = line[0]
            lines.append(
                LineSegment(
                    x1=float(x1),
                    y1=float(y1),
                    x2=float(x2),
                    y2=float(y2),
                )
            )

    logger.info("Extracted %d line segments from wall mask", len(lines))
    return lines


def measure_wall_thickness(
    wall_mask: np.ndarray,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
) -> float:
    """Measure wall thickness at the midpoint of a line segment.

    Casts a ray perpendicular to the wall at its midpoint and counts
    consecutive dark (wall) pixels to determine thickness.

    Returns thickness in pixels.
    """
    h, w = wall_mask.shape[:2]

    mid_x = (x1 + x2) / 2.0
    mid_y = (y1 + y2) / 2.0

    dx = x2 - x1
    dy = y2 - y1
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return 0.0

    # Perpendicular direction (normalised)
    perp_x = -dy / length
    perp_y = dx / length

    # Cast ray in both directions from midpoint
    max_dist = 100
    thickness = 0

    for direction in [1, -1]:
        for d in range(1, max_dist):
            px = int(round(mid_x + direction * d * perp_x))
            py = int(round(mid_y + direction * d * perp_y))

            if px < 0 or px >= w or py < 0 or py >= h:
                break

            if wall_mask[py, px] > 0:
                thickness += 1
            else:
                break

    # Add 1 for the midpoint pixel itself
    if 0 <= int(round(mid_x)) < w and 0 <= int(round(mid_y)) < h:
        if wall_mask[int(round(mid_y)), int(round(mid_x))] > 0:
            thickness += 1

    return float(max(thickness, 1.0))


def _rasterise_pdf_page(path: Path, dpi: int = 200) -> np.ndarray:
    """Render the first page of a PDF to a numpy array for OpenCV processing.

    Uses PyMuPDF to rasterise at the given DPI.
    """
    import pymupdf

    doc = pymupdf.open(str(path))
    try:
        page = doc[0]
        zoom = dpi / 72.0
        mat = pymupdf.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)

        img_data = np.frombuffer(pix.samples, dtype=np.uint8)

        if pix.alpha:
            img_data = img_data.reshape(pix.height, pix.width, 4)
            img_data = cv2.cvtColor(img_data, cv2.COLOR_RGBA2BGR)
        else:
            img_data = img_data.reshape(pix.height, pix.width, 3)
            img_data = cv2.cvtColor(img_data, cv2.COLOR_RGB2BGR)

        return img_data
    finally:
        doc.close()
