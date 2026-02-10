"""
Semantic parsing router with Gemini + CubiCasa5K hybrid pipeline.

Provides the /parse/semantic endpoint that uses Gemini Pro Vision to
semantically analyze floor plans, then feeds the results into CubiCasa5K
for enhanced wall detection.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import cv2
from fastapi import APIRouter, HTTPException, UploadFile, Query

from app.models.semantic_schemas import SemanticParseResponse
from app.services.pipeline import FloorPlanPipeline, to_semantic_parse_response

logger = logging.getLogger(__name__)

router = APIRouter()

# Supported content types
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp",
}

# Maximum file size (20MB)
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024


def _get_suffix(content_type: str) -> str:
    """Get file suffix from content type."""
    suffix_map = {
        "application/pdf": ".pdf",
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
    }
    return suffix_map.get(content_type, ".png")


def _rasterize_pdf(pdf_path: Path, dpi: int = 200, page_number: int = 0) -> "np.ndarray":
    """Rasterize a PDF page to an image.

    Args:
        pdf_path: Path to PDF file
        dpi: Resolution for rasterization
        page_number: 0-indexed page number (default: 0, use -1 for largest page)
    """
    import fitz  # PyMuPDF

    doc = fitz.open(str(pdf_path))

    # If page_number is -1, find the page with most content (likely the floor plan)
    if page_number < 0 or page_number >= len(doc):
        # Default to first page if invalid
        page_number = 0

    page = doc[page_number]

    # Render at specified DPI
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)

    # Convert to numpy array (RGB)
    import numpy as np

    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
        pix.height, pix.width, pix.n
    )

    # Convert RGB to BGR for OpenCV
    if pix.n == 3:
        img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
    elif pix.n == 4:
        img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)
    else:
        img_bgr = img_array

    doc.close()
    return img_bgr


@router.post("/semantic", response_model=SemanticParseResponse)
async def parse_semantic(
    file: UploadFile,
    use_fallback: bool = Query(
        default=True,
        description="Fall back to CubiCasa5K only if Gemini fails",
    ),
    combination_mode: str = Query(
        default="semantic_priority",
        description="How to combine Gemini and CubiCasa5K: semantic_priority, intersection, union",
    ),
    page: int = Query(
        default=1,
        description="PDF page number (1-indexed). Use 1 for first page.",
        ge=1,
    ),
) -> SemanticParseResponse:
    """
    Parse floor plan using Gemini semantic analysis + CubiCasa5K hybrid pipeline.

    This endpoint:
    1. Sends the floor plan to Gemini Pro Vision for semantic analysis
    2. Renders a color-coded semantic image from Gemini's response
    3. Feeds the semantic image into CubiCasa5K for enhanced wall detection
    4. Combines both results for maximum accuracy

    Returns both structured element data and a color-coded semantic image,
    along with backward-compatible wall segments for the /generate endpoint.

    Args:
        file: Floor plan file (PDF, PNG, JPEG, or WebP)
        use_fallback: If True, falls back to CubiCasa5K-only when Gemini fails
        combination_mode: How to combine the two detection methods:
            - "semantic_priority": Use Gemini as base, fill gaps with CubiCasa5K
            - "intersection": Only keep pixels both methods agree on (high precision)
            - "union": Keep pixels from either method (high recall)

    Returns:
        SemanticParseResponse with elements, semantic image, and wall segments
    """
    # Validate file type
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. "
            f"Allowed: {', '.join(ALLOWED_CONTENT_TYPES)}",
        )

    # Read file content
    contents = await file.read()

    # Validate file size
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File too large: {len(contents)} bytes. Maximum: {MAX_FILE_SIZE_BYTES} bytes",
        )

    # Validate combination mode
    valid_modes = {"semantic_priority", "intersection", "union"}
    if combination_mode not in valid_modes:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid combination_mode: {combination_mode}. Valid: {valid_modes}",
        )

    # Save to temp file and load as image
    import numpy as np

    with tempfile.NamedTemporaryFile(
        suffix=_get_suffix(file.content_type),
        delete=False,
    ) as tmp:
        tmp.write(contents)
        tmp.flush()
        tmp_path = Path(tmp.name)

    try:
        # Load image (rasterize PDF if needed)
        if file.content_type == "application/pdf":
            # page is 1-indexed from query, convert to 0-indexed
            image = _rasterize_pdf(tmp_path, page_number=page - 1)
        else:
            image = cv2.imread(str(tmp_path))

        if image is None:
            raise HTTPException(
                status_code=400,
                detail="Could not read image file",
            )

        # Process through the hybrid pipeline
        pipeline = FloorPlanPipeline(
            enable_semantic=True,
            fallback_enabled=use_fallback,
        )

        try:
            result = pipeline.process(image, combination_mode=combination_mode)
        except Exception as e:
            logger.error("Pipeline processing failed: %s", e)
            raise HTTPException(
                status_code=500,
                detail=f"Processing failed: {str(e)}",
            )

        # Convert to response model
        response = to_semantic_parse_response(result)
        return response

    finally:
        # Clean up temp file
        try:
            tmp_path.unlink()
        except Exception:
            pass


@router.get("/semantic/health")
async def semantic_health():
    """
    Check if the semantic pipeline is available.

    Returns status of Gemini API and CubiCasa5K model.
    """
    import os

    gemini_key_set = bool(os.environ.get("GEMINI_API_KEY"))

    # Try to check ML availability, but handle missing dependencies gracefully
    ml_available = False
    try:
        from app.services.ml_wall_segmenter import is_ml_available
        ml_available = is_ml_available()
    except (ImportError, ModuleNotFoundError):
        # PyTorch or other ML dependencies not installed
        ml_available = False

    return {
        "gemini_api_key_configured": gemini_key_set,
        "cubicasa_model_available": ml_available,
        "semantic_pipeline_ready": gemini_key_set,
        "fallback_ready": ml_available,
    }
