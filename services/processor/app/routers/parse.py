"""Parse router - accepts a floor plan file and returns detected walls."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from app.models.schemas import (
    FileType,
    LineSegment,
    ParseResponse,
    ScaleInfo,
    WallSegment,
)
from app.services.image_parser import parse_image
from app.services.pdf_parser import parse_pdf, detect_pdf_type
from app.services.scale_detector import detect_scale
from app.services.wall_detector import detect_walls

logger = logging.getLogger(__name__)

router = APIRouter()

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp",
}

MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB


@router.post("", response_model=ParseResponse)
async def parse_floor_plan(
    file: UploadFile,
) -> ParseResponse:
    """Parse an uploaded floor plan file and return detected walls.

    Accepts PDF (vector or scanned) and image files (PNG, JPEG, WebP).
    Detects whether a PDF contains vector paths or is a scanned raster image,
    then routes to the appropriate parser.
    """
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. "
            f"Accepted types: PDF, PNG, JPEG, WebP.",
        )

    contents = await file.read()

    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail="File must be under 20 MB.",
        )

    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    suffix = _get_suffix(file.content_type)

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
        tmp.write(contents)
        tmp.flush()
        tmp_path = Path(tmp.name)

        try:
            if file.content_type == "application/pdf":
                return _handle_pdf(tmp_path)
            else:
                return _handle_image(tmp_path)
        except Exception as exc:
            logger.error("Failed to parse floor plan: %s", exc, exc_info=True)
            raise HTTPException(
                status_code=500,
                detail="Failed to parse floor plan. Please check the file format.",
            ) from exc


def _get_suffix(content_type: str | None) -> str:
    """Map MIME type to file extension."""
    mapping = {
        "application/pdf": ".pdf",
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
    }
    return mapping.get(content_type or "", ".bin")


def _handle_pdf(path: Path) -> ParseResponse:
    """Parse a PDF floor plan, routing to vector or raster pipeline."""
    file_type = detect_pdf_type(path)
    raw_lines: list[LineSegment]
    page_width: float
    page_height: float

    if file_type == FileType.VECTOR_PDF:
        raw_lines, page_width, page_height = parse_pdf(path)
        walls = detect_walls(raw_lines)
    else:
        raw_lines, page_width, page_height, wall_mask = parse_image(
            path, is_pdf=True
        )
        walls = detect_walls(raw_lines, wall_mask=wall_mask)

    scale = detect_scale(raw_lines, page_width, page_height)

    return ParseResponse(
        file_type=file_type,
        walls=walls,
        raw_lines=raw_lines,
        scale=scale,
        page_width=page_width,
        page_height=page_height,
    )


def _handle_image(path: Path) -> ParseResponse:
    """Parse an image floor plan using ML pipeline."""
    raw_lines, page_width, page_height, wall_mask = parse_image(
        path, is_pdf=False
    )
    walls = detect_walls(raw_lines, wall_mask=wall_mask)
    scale = detect_scale(raw_lines, page_width, page_height)

    return ParseResponse(
        file_type=FileType.IMAGE,
        walls=walls,
        raw_lines=raw_lines,
        scale=scale,
        page_width=page_width,
        page_height=page_height,
    )
