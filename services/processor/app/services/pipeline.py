"""
Hybrid floor plan processing pipeline: Gemini + CubiCasa5K.

This pipeline orchestrates the complete floor plan processing flow:
1. INPUT: Raw floor plan (PNG/JPG/PDF)
2. GEMINI PREPROCESSING: Semantic analysis + color-coded image
3. CUBICASA5K ENHANCED: Feed semantic image to CubiCasa5K
4. ELEMENT EXTRACTION: Extract elements by color
5. 3D GENERATION: Create mesh with appropriate heights/geometry
6. OUTPUT: GLB/OBJ/MTL files

The key insight is that Gemini provides semantic understanding (what IS this element?)
while CubiCasa5K provides precise boundary detection (where EXACTLY is it?).
Together they're far more accurate than either alone.
"""

from __future__ import annotations

import base64
import logging
import os
import time
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

from app.models.schemas import (
    WallSegment,
    LineSegment,
    ScaleInfo,
    ScaleConfidence,
)
from app.models.semantic_schemas import (
    FloorPlanAnalysis,
    SemanticElement,
    SemanticParseResponse,
)

logger = logging.getLogger(__name__)


class PipelineResult:
    """Result from the floor plan processing pipeline."""

    def __init__(
        self,
        walls: list[WallSegment],
        raw_lines: list[LineSegment],
        scale: ScaleInfo,
        elements: list[SemanticElement],
        semantic_image: Optional[np.ndarray],
        original_image: Optional[np.ndarray],
        analysis: Optional[FloorPlanAnalysis],
        page_width: float,
        page_height: float,
        gemini_used: bool,
        fallback_used: bool,
        processing_time_ms: int,
        notes: list[str],
        wall_contours: Optional[list[dict]] = None,
    ):
        self.walls = walls
        self.raw_lines = raw_lines
        self.scale = scale
        self.elements = elements
        self.semantic_image = semantic_image
        self.original_image = original_image
        self.analysis = analysis
        self.page_width = page_width
        self.page_height = page_height
        self.gemini_used = gemini_used
        self.fallback_used = fallback_used
        self.processing_time_ms = processing_time_ms
        self.notes = notes
        self.wall_contours = wall_contours or []


class FloorPlanPipeline:
    """
    Orchestrates the complete floor plan processing pipeline.

    Architecture:
    ```
    Raw Floor Plan
         ↓
    Gemini Semantic Analysis ──────────────────┐
         ↓                                      │
    Color-coded Semantic Image                  │
         ↓                                      │
    CubiCasa5K (enhanced by clean input)        │
         ↓                                      │
    Combine: Semantic elements + CubiCasa5K mask │
         ↓                                      ↓
    Enhanced Wall Detection            Structured Element Data
         ↓                                      │
         └──────────────────┬───────────────────┘
                            ↓
                     3D Mesh Generation
                            ↓
                      GLB/OBJ/MTL
    ```
    """

    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        enable_semantic: bool = True,
        fallback_enabled: bool = True,
    ):
        """
        Initialize the pipeline.

        Args:
            gemini_api_key: Google AI API key (or use GEMINI_API_KEY env var)
            enable_semantic: Whether to use Gemini semantic preprocessing
            fallback_enabled: Allow fallback to CubiCasa5K-only if Gemini fails
        """
        self.enable_semantic = enable_semantic and self._check_semantic_enabled()
        self.fallback_enabled = fallback_enabled
        self.gemini_api_key = gemini_api_key

        self._preprocessor = None  # Lazy load

        logger.info(
            "FloorPlanPipeline initialized: semantic=%s, fallback=%s",
            self.enable_semantic,
            self.fallback_enabled,
        )

    def _check_semantic_enabled(self) -> bool:
        """Check if semantic processing is enabled via environment."""
        env_flag = os.environ.get("ENABLE_SEMANTIC_PREPROCESSING", "true")
        return env_flag.lower() in ("true", "1", "yes")

    @property
    def preprocessor(self):
        """Lazy-load the Gemini preprocessor."""
        if self._preprocessor is None:
            from app.services.gemini_preprocessor import GeminiFloorPlanPreprocessor

            self._preprocessor = GeminiFloorPlanPreprocessor(
                api_key=self.gemini_api_key
            )
        return self._preprocessor

    def process(
        self,
        image: np.ndarray,
        combination_mode: str = "semantic_priority",
    ) -> PipelineResult:
        """
        Process a floor plan image through the hybrid pipeline.

        Args:
            image: Input image in BGR format (OpenCV convention)
            combination_mode: How to combine Gemini and CubiCasa5K results:
                - "semantic_priority": Use semantic as base, fill gaps with CubiCasa5K
                - "intersection": Only keep pixels both methods agree on
                - "union": Keep pixels from either method

        Returns:
            PipelineResult with walls, elements, and semantic image
        """
        start_time = time.time()
        height, width = image.shape[:2]
        notes: list[str] = []

        gemini_used = False
        fallback_used = False
        analysis: Optional[FloorPlanAnalysis] = None
        semantic_image: Optional[np.ndarray] = None

        # CRITICAL: Gemini AI processing is required - fail if disabled
        # User requirement: "dont render ANY 3d if it doesnt run the AI process"
        if not self.enable_semantic:
            logger.error("Semantic processing is disabled but Gemini AI is required for 3D generation")
            raise ValueError("Gemini AI processing is required but semantic processing is disabled. Set ENABLE_SEMANTIC_PREPROCESSING=true to enable.")

        # Step 1: Try Gemini to GENERATE a color-coded semantic image directly
        if self.enable_semantic:
            max_retries = 2
            for attempt in range(max_retries + 1):
                try:
                    logger.info("Step 1a: Asking Gemini to generate semantic color-coded image (attempt %d/%d)...", attempt + 1, max_retries + 1)

                    # Ask Gemini to generate a color-coded version of the floor plan
                    # This is the key step - Gemini creates the image, not us
                    semantic_image = self.preprocessor.generate_semantic_image_sync(image)

                    if semantic_image is None:
                        if attempt < max_retries:
                            logger.warning("Gemini did not generate an image, retrying...")
                            continue
                        raise ValueError("Gemini failed to generate semantic image after retries")

                    gemini_used = True
                    notes.append("Gemini generated color-coded semantic image")
                    logger.info("Received semantic image from Gemini (%dx%d)",
                               semantic_image.shape[1], semantic_image.shape[0])

                    # Step 1b: Also get scale and room analysis (JSON response)
                    logger.info("Step 1b: Running Gemini analysis for scale and room detection...")
                    analysis = self.preprocessor.analyze_floor_plan_sync(image)
                    notes.append(f"Gemini detected {len(analysis.rooms)} rooms")

                    break  # Success, exit retry loop

                except Exception as e:
                    if attempt < max_retries:
                        logger.warning("Gemini attempt %d failed: %s, retrying...", attempt + 1, e)
                        continue

                    logger.error("Gemini semantic analysis failed after %d attempts: %s", max_retries + 1, e)
                    notes.append(f"Gemini failed: {e}")

                    # CRITICAL: No fallback allowed - Gemini is required for 3D generation
                    # User requirement: "dont render ANY 3d if it doesnt run the AI process"
                    raise ValueError(f"Gemini AI processing is required but failed: {e}. Cannot generate 3D model without AI analysis.")

        # Step 2: Extract walls from the COLOR-CODED semantic image (red pixels = walls)
        walls: list[WallSegment] = []
        raw_lines: list[LineSegment] = []

        # Wall contours for direct 3D extrusion
        wall_contours: list[dict] = []

        if gemini_used and semantic_image is not None:
            # Extract walls by detecting RED pixels in the Gemini-generated image
            # This is the user's requested approach - walls from colors, not JSON coordinates
            logger.info("Step 2: Extracting walls from semantic image colors (red = walls)...")

            from app.services.gemini_preprocessor import (
                extract_walls_from_semantic_image,
                extract_wall_contours_from_semantic_image,
            )

            # Extract wall segments from red pixels
            # Use default tolerance=20 (reduced from 30 to prevent color confusion)
            wall_tuples = extract_walls_from_semantic_image(semantic_image)

            # Convert tuples to WallSegment objects
            for x1, y1, x2, y2, thickness in wall_tuples:
                walls.append(
                    WallSegment(
                        x1=float(x1),
                        y1=float(y1),
                        x2=float(x2),
                        y2=float(y2),
                        thickness=float(thickness),
                    )
                )
                raw_lines.append(
                    LineSegment(x1=float(x1), y1=float(y1), x2=float(x2), y2=float(y2))
                )

            notes.append(f"Extracted {len(walls)} walls from semantic image colors")
            logger.info("Extracted %d wall segments from red pixels in semantic image", len(walls))

            # Step 2b: Extract wall contours for direct 3D extrusion
            # This is the contour-based approach: contours = wall footprints ready to extrude
            logger.info("Step 2b: Extracting wall contours for 3D extrusion...")
            wall_contours = extract_wall_contours_from_semantic_image(semantic_image, min_area=500)  # Increased to filter noise
            notes.append(f"Extracted {len(wall_contours)} wall contours for 3D extrusion")
            logger.info("Extracted %d wall contours for direct 3D extrusion", len(wall_contours))

            # If color detection found very few walls, supplement with CV detection
            if len(walls) < 4:
                logger.warning("Color detection found only %d walls, supplementing with CV detection", len(walls))
                wall_mask = self._cv_wall_detection(image)
                from app.services.image_parser import _extract_lines_from_mask
                from app.services.wall_detector import detect_walls
                cv_lines = _extract_lines_from_mask(wall_mask, height, width)
                cv_walls = detect_walls(cv_lines, wall_mask=wall_mask)
                # Add CV walls that don't overlap with color-detected walls
                added_count = 0
                for cv_wall in cv_walls:
                    if not self._wall_overlaps(cv_wall, walls):
                        walls.append(cv_wall)
                        added_count += 1
                if added_count > 0:
                    notes.append(f"Added {added_count} supplementary CV walls")
        else:
            # CRITICAL: No fallback allowed - Gemini is required for 3D generation
            # User requirement: "dont render ANY 3d if it doesnt run the AI process"
            logger.error("No semantic image available from Gemini - cannot proceed with 3D generation")
            raise ValueError("Gemini AI processing is required but no semantic image was generated. Cannot generate 3D model without AI analysis.")

        # Step 4: Detect scale - prefer Gemini's detection
        logger.info("Step 4: Detecting scale...")

        from app.services.scale_detector import detect_scale

        # First, try to use Gemini's scale detection
        scale = None
        if gemini_used and analysis and analysis.scale_detection:
            gemini_scale = analysis.scale_detection
            if gemini_scale.pixels_per_meter and gemini_scale.pixels_per_meter > 0:
                # Convert pixels_per_meter to mm_per_pixel (what ScaleInfo uses)
                # pixels_per_meter = 10 means 10 pixels = 1 meter = 1000mm
                # So mm_per_pixel = 1000 / 10 = 100
                mm_per_pixel = 1000.0 / gemini_scale.pixels_per_meter

                # Map confidence to ScaleConfidence enum
                confidence_map = {
                    "high": ScaleConfidence.HIGH,
                    "medium": ScaleConfidence.MEDIUM,
                    "low": ScaleConfidence.LOW,
                }
                confidence = confidence_map.get(
                    gemini_scale.confidence.lower() if gemini_scale.confidence else "low",
                    ScaleConfidence.LOW
                )

                # Convert mm_per_pixel back to pixels_per_mm for ScaleInfo
                # mm_per_pixel = 1000 / pixels_per_meter
                # pixels_per_mm = 1 / mm_per_pixel = pixels_per_meter / 1000
                pixels_per_mm = gemini_scale.pixels_per_meter / 1000.0

                scale = ScaleInfo(
                    pixels_per_mm=pixels_per_mm,
                    confidence=confidence,
                    detected_reference=f"Gemini: {gemini_scale.detected_scale}",
                )
                notes.append(
                    f"Scale from Gemini: {gemini_scale.detected_scale} "
                    f"({gemini_scale.pixels_per_meter:.1f} px/m = {mm_per_pixel:.2f} mm/px, confidence: {gemini_scale.confidence})"
                )
                logger.info(
                    "Using Gemini scale detection: %.4f px/mm (%.2f mm/px, %.1f px/m), confidence: %s",
                    pixels_per_mm,
                    mm_per_pixel,
                    gemini_scale.pixels_per_meter,
                    gemini_scale.confidence,
                )

        # Fallback to old scale detection if Gemini didn't provide scale
        if scale is None:
            scale = detect_scale(raw_lines, float(width), float(height))
            notes.append("Scale detection via traditional method (no Gemini scale)")

        # Step 5: Extract elements from semantic image colors (doors, windows, fixtures, etc.)
        elements: list[SemanticElement] = []
        if gemini_used and semantic_image is not None:
            logger.info("Step 5: Extracting elements by color from semantic image...")
            from app.services.gemini_preprocessor import extract_elements_by_color

            # Extract key element types by their color in the semantic image
            element_types_to_extract = [
                "window", "sliding_door", "hinged_door",
                "toilet", "bathtub", "shower",
                "kitchen_counter", "kitchen_island",
                "sofa", "bed_double", "dining_table",
            ]

            for elem_type in element_types_to_extract:
                detected = extract_elements_by_color(semantic_image, elem_type, tolerance=25)
                for det in detected:
                    # Convert to SemanticElement format
                    elements.append(
                        SemanticElement(
                            id=det["id"],  # Required field from color detection
                            type=det["type"],
                            geometry={
                                "type": "rectangle",
                                "x": det["bbox"]["x"],
                                "y": det["bbox"]["y"],
                                "width": det["bbox"]["width"],
                                "height": det["bbox"]["height"],
                            },
                            confidence=0.8,  # Color detection confidence
                            properties=None,
                        )
                    )

            notes.append(f"Extracted {len(elements)} elements from semantic colors")
            logger.info("Extracted %d elements by color detection", len(elements))

        processing_time_ms = int((time.time() - start_time) * 1000)

        logger.info(
            "Pipeline complete: %d walls, %d elements, %dms",
            len(walls),
            len(elements),
            processing_time_ms,
        )

        return PipelineResult(
            walls=walls,
            raw_lines=raw_lines,
            scale=scale,
            elements=elements,
            semantic_image=semantic_image,
            original_image=image,  # Keep original floor plan for display
            analysis=analysis,
            page_width=float(width),
            page_height=float(height),
            gemini_used=gemini_used,
            fallback_used=fallback_used,
            processing_time_ms=processing_time_ms,
            notes=notes,
            wall_contours=wall_contours,
        )

    def _extract_walls_from_gemini(
        self, analysis: FloorPlanAnalysis, width: int, height: int
    ) -> Tuple[list[WallSegment], list[LineSegment]]:
        """
        Extract wall segments directly from Gemini's element analysis.

        Gemini returns walls as polygon elements. We convert these to wall segments
        by extracting line segments from the polygon edges.
        """
        walls: list[WallSegment] = []
        raw_lines: list[LineSegment] = []

        # Find wall elements from Gemini's analysis
        wall_types = {"exterior_wall", "interior_wall", "load_bearing_wall"}

        for element in analysis.elements:
            if element.type not in wall_types:
                continue

            # Extract wall segments from element geometry
            geom = element.geometry  # geometry is a dict
            geom_type = geom.get("type") if isinstance(geom, dict) else None

            if geom_type == "polygon" and geom.get("coordinates"):
                # Polygon: convert edges to wall segments
                coords = geom.get("coordinates")
                for i in range(len(coords)):
                    x1, y1 = coords[i]
                    x2, y2 = coords[(i + 1) % len(coords)]

                    # Skip very short segments
                    length = np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
                    if length < 10:
                        continue

                    # Estimate thickness from element properties or use default
                    thickness = 10.0
                    if element.properties and element.properties.thickness_px:
                        thickness = float(element.properties.thickness_px)

                    walls.append(
                        WallSegment(
                            x1=float(x1),
                            y1=float(y1),
                            x2=float(x2),
                            y2=float(y2),
                            thickness=thickness,
                        )
                    )
                    raw_lines.append(
                        LineSegment(
                            x1=float(x1), y1=float(y1), x2=float(x2), y2=float(y2)
                        )
                    )

            elif geom_type == "line":
                # Line geometry: use directly
                x1 = geom.get("x1")
                y1 = geom.get("y1")
                x2 = geom.get("x2")
                y2 = geom.get("y2")
                if (
                    x1 is not None
                    and y1 is not None
                    and x2 is not None
                    and y2 is not None
                ):
                    thickness = 10.0
                    if element.properties and element.properties.thickness_px:
                        thickness = float(element.properties.thickness_px)

                    walls.append(
                        WallSegment(
                            x1=x1,
                            y1=y1,
                            x2=x2,
                            y2=y2,
                            thickness=thickness,
                        )
                    )
                    raw_lines.append(
                        LineSegment(
                            x1=x1,
                            y1=y1,
                            x2=x2,
                            y2=y2,
                        )
                    )

            elif geom_type == "rectangle":
                # Rectangle: convert to 4 wall segments
                rx = geom.get("x")
                ry = geom.get("y")
                rw = geom.get("width")
                rh = geom.get("height")
                if (
                    rx is not None
                    and ry is not None
                    and rw is not None
                    and rh is not None
                ):
                    x, y = rx, ry
                    w, h = rw, rh
                    thickness = 10.0
                    if element.properties and element.properties.thickness_px:
                        thickness = float(element.properties.thickness_px)

                    # Four edges of rectangle
                    edges = [
                        (x, y, x + w, y),  # Top
                        (x + w, y, x + w, y + h),  # Right
                        (x + w, y + h, x, y + h),  # Bottom
                        (x, y + h, x, y),  # Left
                    ]
                    for x1, y1, x2, y2 in edges:
                        walls.append(
                            WallSegment(
                                x1=x1, y1=y1, x2=x2, y2=y2, thickness=thickness
                            )
                        )
                        raw_lines.append(
                            LineSegment(x1=x1, y1=y1, x2=x2, y2=y2)
                        )

        logger.info(
            "Extracted %d wall segments from %d Gemini wall elements",
            len(walls),
            sum(1 for e in analysis.elements if e.type in wall_types),
        )

        return walls, raw_lines

    def _wall_overlaps(
        self, wall: WallSegment, existing_walls: list[WallSegment], threshold: float = 20.0
    ) -> bool:
        """Check if a wall segment overlaps with any existing wall."""
        for existing in existing_walls:
            # Check if midpoints are close
            mid1_x = (wall.x1 + wall.x2) / 2
            mid1_y = (wall.y1 + wall.y2) / 2
            mid2_x = (existing.x1 + existing.x2) / 2
            mid2_y = (existing.y1 + existing.y2) / 2

            dist = np.sqrt((mid1_x - mid2_x) ** 2 + (mid1_y - mid2_y) ** 2)
            if dist < threshold:
                return True

        return False

    def _cv_wall_detection(self, image: np.ndarray) -> np.ndarray:
        """
        Fallback CV-based wall detection when ML is unavailable.

        Uses edge detection and morphological operations.
        """
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Adaptive threshold to handle varying lighting
        binary = cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            11,
            2,
        )

        # Morphological operations to clean up
        kernel = np.ones((3, 3), np.uint8)
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel)

        return cleaned


def process_floor_plan(
    image_path: Path,
    gemini_api_key: Optional[str] = None,
    combination_mode: str = "semantic_priority",
) -> PipelineResult:
    """
    Convenience function to process a floor plan file.

    Args:
        image_path: Path to floor plan image or PDF
        gemini_api_key: Optional API key (uses env var if not provided)
        combination_mode: How to combine Gemini and CubiCasa5K

    Returns:
        PipelineResult
    """
    # Load image
    if image_path.suffix.lower() == ".pdf":
        from app.services.image_parser import _rasterize_pdf

        image = _rasterize_pdf(image_path)
    else:
        image = cv2.imread(str(image_path))

    if image is None:
        raise ValueError(f"Could not load image: {image_path}")

    pipeline = FloorPlanPipeline(gemini_api_key=gemini_api_key)
    return pipeline.process(image, combination_mode=combination_mode)


def to_semantic_parse_response(
    result: PipelineResult,
) -> SemanticParseResponse:
    """
    Convert a PipelineResult to a SemanticParseResponse for the API.

    Args:
        result: Pipeline processing result

    Returns:
        SemanticParseResponse ready for JSON serialization
    """
    # Encode semantic image as base64 PNG
    semantic_base64 = ""
    if result.semantic_image is not None:
        _, png_buffer = cv2.imencode(".png", result.semantic_image)
        semantic_base64 = base64.b64encode(png_buffer).decode("ascii")

    # Encode original floor plan image as base64 PNG
    original_base64 = ""
    if result.original_image is not None:
        _, png_buffer = cv2.imencode(".png", result.original_image)
        original_base64 = base64.b64encode(png_buffer).decode("ascii")

    rooms = result.analysis.rooms if result.analysis else []

    # Convert wall contours to JSON-serializable format
    # Note: numpy types need to be converted to Python native types
    serializable_contours = []
    for contour in result.wall_contours:
        serializable_contours.append({
            'points': contour.get('points', []),
            'is_outer': bool(contour.get('is_outer', True)),  # numpy bool -> Python bool
            'children': [int(c) for c in contour.get('children', [])],  # numpy int -> Python int
            'contour_idx': int(contour.get('contour_idx', -1)),
            'area': float(contour.get('area', 0)),
        })

    return SemanticParseResponse(
        page_width=result.page_width,
        page_height=result.page_height,
        elements=result.elements,
        rooms=rooms,
        semantic_image_base64=semantic_base64,
        original_image_base64=original_base64,
        walls=result.walls,
        raw_lines=result.raw_lines,
        scale=result.scale,
        wall_contours=serializable_contours,
        gemini_used=result.gemini_used,
        fallback_used=result.fallback_used,
        processing_time_ms=result.processing_time_ms,
        processing_notes=result.notes,
    )
