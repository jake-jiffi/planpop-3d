"""PDF floor plan parser using PyMuPDF for vector path extraction."""

from __future__ import annotations

import logging
from pathlib import Path

import pymupdf

from app.models.schemas import FileType, LineSegment

logger = logging.getLogger(__name__)


def detect_pdf_type(path: Path) -> FileType:
    """Determine whether a PDF contains vector drawings or is a scanned raster.

    Heuristic: if the first page has more drawing operations than embedded
    images, treat it as a vector PDF. Otherwise treat it as raster/scanned.
    """
    doc = pymupdf.open(str(path))
    try:
        page = doc[0]
        drawings = page.get_drawings()
        images = page.get_images(full=True)

        drawing_count = len(drawings)
        image_count = len(images)

        logger.info(
            "PDF type detection: %d drawings, %d images",
            drawing_count,
            image_count,
        )

        # If there are meaningful vector paths, treat as vector PDF
        if drawing_count > 10 and drawing_count > image_count:
            return FileType.VECTOR_PDF
        return FileType.RASTER_PDF
    finally:
        doc.close()


def parse_pdf(path: Path) -> tuple[list[LineSegment], float, float]:
    """Extract line segments from vector paths in a PDF.

    Uses PyMuPDF's get_drawings() to pull out all drawn paths on the first
    page and converts them into LineSegment objects.

    Returns:
        Tuple of (line_segments, page_width, page_height).
    """
    doc = pymupdf.open(str(path))
    try:
        page = doc[0]
        page_width = page.rect.width
        page_height = page.rect.height

        drawings = page.get_drawings()
        lines: list[LineSegment] = []

        for drawing in drawings:
            items = drawing.get("items", [])
            for item in items:
                item_type = item[0]

                if item_type == "l":
                    # Line: ("l", start_point, end_point)
                    p1 = item[1]
                    p2 = item[2]
                    lines.append(
                        LineSegment(
                            x1=float(p1.x),
                            y1=float(p1.y),
                            x2=float(p2.x),
                            y2=float(p2.y),
                        )
                    )

                elif item_type == "re":
                    # Rectangle: ("re", rect)
                    # Convert rectangle to four line segments
                    rect = item[1]
                    corners = [
                        (rect.x0, rect.y0),
                        (rect.x1, rect.y0),
                        (rect.x1, rect.y1),
                        (rect.x0, rect.y1),
                    ]
                    for i in range(4):
                        x1, y1 = corners[i]
                        x2, y2 = corners[(i + 1) % 4]
                        lines.append(
                            LineSegment(x1=x1, y1=y1, x2=x2, y2=y2)
                        )

                elif item_type == "c":
                    # Cubic bezier: ("c", p1, p2, p3, p4)
                    # Approximate as a straight line from first to last control point
                    p1 = item[1]
                    p4 = item[4]
                    lines.append(
                        LineSegment(
                            x1=float(p1.x),
                            y1=float(p1.y),
                            x2=float(p4.x),
                            y2=float(p4.y),
                        )
                    )

        # Filter out very short lines (noise)
        min_length_sq = 3.0 ** 2
        lines = [
            seg
            for seg in lines
            if (seg.x2 - seg.x1) ** 2 + (seg.y2 - seg.y1) ** 2 >= min_length_sq
        ]

        logger.info("Extracted %d line segments from vector PDF", len(lines))
        return lines, page_width, page_height
    finally:
        doc.close()
