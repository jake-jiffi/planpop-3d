"""
Gemini-powered floor plan pre-processor.

This module uses Gemini to color-code an existing floor plan image with
semantic colors. The key difference from previous approaches is that
Gemini OVERLAYS colors onto the original image rather than generating
a new image from scratch. This preserves:
- Original text labels and room names
- Exact proportions and scale
- Recognizable floor plan structure

Color scheme (pure RGB for reliable detection):
- Walls = Red (255, 0, 0)
- Windows = Red (255, 0, 0) - same as walls to capture full envelope
- Doors = Blue (0, 0, 255)
- Scale bar = Magenta (255, 0, 255)
- Text = Green (0, 255, 0)
- Stairs = Yellow (255, 255, 0)
- Counters = NOT colored (left as original to avoid confusion with red)

The color-coded image is then used for wall extraction via color detection.
"""

import asyncio
import base64
import io
import json
import logging
import os
import re
import time
from typing import Optional

import cv2
import numpy as np

from app.services.semantic_wall_extractor import _extract_wall_segments_from_mask

from app.models.semantic_schemas import (
    FloorPlanAnalysis,
    SemanticElement,
    RoomInfo,
    RoomType,
    RoomDimensions,
    ElementProperties,
    ScaleDetection,
    ReferenceMeasurement,
    InferredDimensions,
)
from app.services.semantic_colors import SEMANTIC_COLOR_PALETTE

logger = logging.getLogger(__name__)

# Prompt for Gemini to color-code the floor plan image
# NOTE: Gemini Pro is excellent at IDENTIFYING walls accurately. Wall thickness is handled by code.
# UPDATE: Windows are now colored RED (same as walls) to capture the full building envelope.
GEMINI_IMAGE_GENERATION_PROMPT = """
You are an expert architectural floor plan image editor.

Color-code the architectural elements on this floor plan by adding color overlays:

WALLS - RED RGB(255, 0, 0):
- Color ALL wall lines with pure red RGB(255, 0, 0)
- Include ALL walls: exterior walls, interior walls, partition walls
- Color every black line that represents a wall boundary
- Use EXACTLY RGB(255, 0, 0) for all walls

WINDOWS - REPLACE WITH SOLID RED RGB(255, 0, 0):
- CRITICAL: Windows must be FILLED with SOLID RED, not just outlined
- Windows typically appear as parallel lines, gaps in walls, or small dashes indicating glazing
- COMPLETELY REPLACE the window with a SOLID RED BLOCK that matches the wall thickness
- The result should look like there is NO window - just continuous solid wall
- Fill the ENTIRE window area with solid red so it becomes indistinguishable from the wall
- This applies to ALL window types: single, double, sliding, fixed, etc.

DOORS - BLUE RGB(0, 0, 255):
- All door types: hinged, sliding, bi-fold, pocket, garage
- Include door swing arcs
- Use EXACTLY RGB(0, 0, 255)

STAIRS - YELLOW RGB(255, 255, 0):
- All staircases
- Use EXACTLY RGB(255, 255, 0)

DO NOT COLOR:
- Room interiors (keep white/original)
- Fixtures (toilets, baths, sinks, showers)
- Appliances (ovens, fridges)
- Furniture
- Counters and benchtops

Output the color-coded floor plan image with walls as solid RED (windows filled in as solid red walls), doors in BLUE.
"""

# Prompt for JSON analysis (scale detection, room info, etc.)
GEMINI_ANALYSIS_PROMPT = """
Analyze this floor plan and provide structured JSON data about:
1. Scale detection (look for measurements, dimensions, scale bars)
2. Room identification and boundaries
3. Any text annotations visible

Return ONLY valid JSON in this format:
{
  "scale_detection": {
    "detected_scale": "1:100",
    "pixels_per_meter": 10.5,
    "confidence": "high",
    "measurement_source": "Room dimension label showing 3.5m",
    "unit_system": "metric",
    "reference_measurements": [
      {"label": "Living room width", "value_text": "3.5m", "value_meters": 3.5, "pixel_distance": 367}
    ],
    "inferred_dimensions": {
      "total_width_m": 12.5,
      "total_height_m": 8.3,
      "total_area_sqm": 103.75
    }
  },
  "rooms": [
    {
      "id": "room_001",
      "type": "BEDROOM",
      "boundary_polygon": [[100,100], [500,100], [500,400], [100,400]],
      "dimensions_m": {"width": 4.0, "length": 3.5},
      "area_sqm": 14.0,
      "name": "Master Bedroom"
    }
  ],
  "processing_notes": ["Scale detected from room dimension label"]
}

ROOM TYPES: LIVING, BEDROOM, BATHROOM, KITCHEN, GARAGE, OUTDOOR, HALLWAY, LAUNDRY, DINING, STUDY, UNKNOWN

Be precise with scale detection - look for ANY numbers that could be measurements.
"""


class GeminiError(Exception):
    """Raised when Gemini API call fails."""
    pass


class GeminiFloorPlanPreprocessor:
    """
    Uses Gemini to generate semantic color-coded floor plan images.

    The key insight is that Gemini generates the color-coded image directly,
    and we then use computer vision to extract walls from the red pixels.
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Gemini preprocessor.

        Args:
            api_key: Google AI API key. If not provided, reads from GEMINI_API_KEY env var.
        """
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY environment variable not set and no api_key provided"
            )

        # Use the new google-genai package for image generation
        try:
            from google import genai
            from google.genai import types

            self._client = genai.Client(api_key=self.api_key)
            self._types = types
            self._use_new_api = True
            logger.info("Using google-genai package (new API with image generation)")
        except ImportError:
            # Fallback to old package (no image generation)
            try:
                import google.generativeai as genai
                self._genai = genai
                self._genai.configure(api_key=self.api_key)
                self._use_new_api = False
                logger.warning("Using legacy google-generativeai package (limited capabilities)")
            except ImportError:
                raise ImportError(
                    "Neither google-genai nor google-generativeai package installed. "
                    "Run: pip install google-genai"
                )

        # Use Gemini 3 Pro Image Preview for image generation (highest quality)
        # Pro model identifies walls accurately (even if thin) - thickness handled in code
        self.image_model = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-3-pro-image-preview")
        # Use Gemini 3 Pro Preview for analysis (best for complex reasoning)
        self.analysis_model = os.environ.get("GEMINI_ANALYSIS_MODEL", "gemini-3-pro-preview")

        logger.info(
            "GeminiFloorPlanPreprocessor initialized - image_model: %s, analysis_model: %s",
            self.image_model, self.analysis_model
        )

    async def generate_semantic_image(
        self,
        image: np.ndarray,
        timeout_seconds: int = 120,
    ) -> Optional[np.ndarray]:
        """
        Ask Gemini to generate a color-coded semantic version of the floor plan.

        Args:
            image: Input floor plan image in BGR format
            timeout_seconds: API call timeout

        Returns:
            Color-coded semantic image in BGR format, or None if generation fails
        """
        from PIL import Image as PILImage

        # Convert BGR to RGB
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        pil_image = PILImage.fromarray(image_rgb)

        height, width = image.shape[:2]

        try:
            logger.info("Requesting Gemini to generate semantic image (%dx%d)", width, height)

            if self._use_new_api:
                # Use new google-genai API with image generation
                return await self._generate_image_new_api(pil_image, timeout_seconds)
            else:
                # Fallback: can't generate images with old API
                logger.warning("Image generation not available with legacy API")
                return None

        except Exception as e:
            logger.error("Failed to generate semantic image: %s", e)
            return None

    async def _generate_image_new_api(
        self,
        pil_image,
        timeout_seconds: int,
    ) -> Optional[np.ndarray]:
        """Generate semantic image using the new google-genai API."""
        from PIL import Image as PILImage

        try:
            # Convert PIL image to bytes
            img_byte_arr = io.BytesIO()
            pil_image.save(img_byte_arr, format='PNG')
            img_bytes = img_byte_arr.getvalue()

            # Create the request with image generation enabled
            response = self._client.models.generate_content(
                model=self.image_model,
                contents=[
                    self._types.Part.from_bytes(
                        data=img_bytes,
                        mime_type="image/png",
                    ),
                    GEMINI_IMAGE_GENERATION_PROMPT,
                ],
                config=self._types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                    temperature=0.2,
                ),
            )

            # Extract the generated image from response
            if not response.candidates:
                logger.warning("No candidates in Gemini response")
                return None

            for part in response.candidates[0].content.parts:
                # Check for inline image data
                if hasattr(part, 'inline_data') and part.inline_data:
                    mime_type = getattr(part.inline_data, 'mime_type', '')
                    if mime_type.startswith("image/"):
                        # Get the image data (might be bytes or base64)
                        image_data = part.inline_data.data

                        # Try to decode - handle both raw bytes and base64
                        if isinstance(image_data, bytes):
                            image_array = np.frombuffer(image_data, np.uint8)
                        else:
                            # Assume base64 string
                            image_array = np.frombuffer(base64.b64decode(image_data), np.uint8)

                        generated_image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

                        if generated_image is not None:
                            gen_h, gen_w = generated_image.shape[:2]
                            orig_h, orig_w = pil_image.size[1], pil_image.size[0]

                            logger.info("Generated semantic image: %dx%d, original: %dx%d",
                                       gen_w, gen_h, orig_w, orig_h)

                            # Resize to match original dimensions if different
                            # This ensures wall coordinates align with the floor plan overlay
                            if gen_w != orig_w or gen_h != orig_h:
                                logger.info("Resizing semantic image from %dx%d to %dx%d",
                                           gen_w, gen_h, orig_w, orig_h)
                                generated_image = cv2.resize(
                                    generated_image,
                                    (orig_w, orig_h),
                                    interpolation=cv2.INTER_NEAREST  # Preserve colors
                                )

                            return generated_image
                        else:
                            logger.warning("Failed to decode image from Gemini response")

            # Log what we did receive for debugging
            logger.warning("No image found in Gemini response. Parts received: %d",
                          len(response.candidates[0].content.parts) if response.candidates else 0)
            for i, part in enumerate(response.candidates[0].content.parts if response.candidates else []):
                if hasattr(part, 'text') and part.text:
                    logger.info("Part %d: text (%d chars)", i, len(part.text))
                if hasattr(part, 'inline_data') and part.inline_data:
                    logger.info("Part %d: inline_data (mime: %s)", i,
                               getattr(part.inline_data, 'mime_type', 'unknown'))
            return None

        except Exception as e:
            logger.error("Image generation failed: %s", e)
            raise GeminiError(f"Failed to generate semantic image: {e}")

    def generate_semantic_image_sync(
        self,
        image: np.ndarray,
        timeout_seconds: int = 120,
    ) -> Optional[np.ndarray]:
        """Synchronous version of generate_semantic_image.

        Uses threading to avoid event loop conflicts when called from FastAPI.
        """
        import concurrent.futures

        def run_in_thread():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                return loop.run_until_complete(
                    self.generate_semantic_image(image, timeout_seconds)
                )
            finally:
                loop.close()

        # Run in a separate thread to avoid event loop conflicts
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_in_thread)
            return future.result(timeout=timeout_seconds + 30)

    async def analyze_floor_plan(
        self,
        image: np.ndarray,
        timeout_seconds: int = 60,
    ) -> FloorPlanAnalysis:
        """
        Get scale detection and room info from the floor plan (JSON response).

        This is separate from image generation - it returns structured data
        about scale, rooms, and measurements.
        """
        from PIL import Image as PILImage

        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        pil_image = PILImage.fromarray(image_rgb)
        height, width = image.shape[:2]

        try:
            logger.info("Analyzing floor plan for scale and room data (%dx%d)", width, height)

            if self._use_new_api:
                response_text = await self._analyze_new_api(pil_image, timeout_seconds)
            else:
                response_text = await self._analyze_legacy_api(pil_image, timeout_seconds)

            return self._parse_response(response_text, (height, width))

        except Exception as e:
            logger.error("Floor plan analysis failed: %s", e)
            # Return minimal analysis on failure
            return FloorPlanAnalysis(
                scale_detection=None,
                detected_scale=None,
                page_dimensions={"width_px": width, "height_px": height},
                elements=[],
                rooms=[],
                processing_notes=[f"Analysis failed: {str(e)}"],
            )

    async def _analyze_new_api(self, pil_image, timeout_seconds: int) -> str:
        """Analyze using new google-genai API."""
        img_byte_arr = io.BytesIO()
        pil_image.save(img_byte_arr, format='PNG')
        img_bytes = img_byte_arr.getvalue()

        response = self._client.models.generate_content(
            model=self.analysis_model,
            contents=[
                self._types.Part.from_bytes(
                    data=img_bytes,
                    mime_type="image/png",
                ),
                GEMINI_ANALYSIS_PROMPT,
            ],
            config=self._types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=8192,
            ),
        )

        return response.text

    async def _analyze_legacy_api(self, pil_image, timeout_seconds: int) -> str:
        """Analyze using legacy google-generativeai API."""
        model = self._genai.GenerativeModel(self.analysis_model)

        response = await model.generate_content_async(
            [GEMINI_ANALYSIS_PROMPT, pil_image],
            generation_config={
                "temperature": 0.1,
                "max_output_tokens": 8192,
            },
            request_options={"timeout": timeout_seconds},
        )

        return response.text

    def analyze_floor_plan_sync(
        self,
        image: np.ndarray,
        timeout_seconds: int = 60,
    ) -> FloorPlanAnalysis:
        """Synchronous version of analyze_floor_plan.

        Uses threading to avoid event loop conflicts when called from FastAPI.
        """
        import concurrent.futures

        def run_in_thread():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                return loop.run_until_complete(
                    self.analyze_floor_plan(image, timeout_seconds)
                )
            finally:
                loop.close()

        # Run in a separate thread to avoid event loop conflicts
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_in_thread)
            return future.result(timeout=timeout_seconds + 30)

    def _parse_response(
        self,
        response_text: str,
        image_shape: tuple[int, int],
    ) -> FloorPlanAnalysis:
        """Parse JSON response from Gemini analysis."""
        height, width = image_shape

        # Extract JSON from response
        json_text = self._extract_json(response_text)

        try:
            data = json.loads(json_text)
        except json.JSONDecodeError as e:
            logger.error("Failed to parse Gemini JSON: %s", e)
            logger.debug("Raw response: %s", response_text[:500])
            return FloorPlanAnalysis(
                scale_detection=None,
                detected_scale=None,
                page_dimensions={"width_px": width, "height_px": height},
                elements=[],
                rooms=[],
                processing_notes=["Failed to parse JSON response"],
            )

        # Log the parsed JSON keys for debugging
        logger.info("Gemini JSON keys: %s", list(data.keys()))

        # Parse scale detection
        scale_detection = self._parse_scale_detection(data.get("scale_detection", {}))

        # Parse rooms
        rooms = []
        raw_rooms = data.get("rooms", [])
        logger.info("Gemini returned %d rooms in JSON response", len(raw_rooms))
        for i, room_data in enumerate(raw_rooms):
            logger.debug("Parsing room %d: %s", i, room_data)
            room = self._parse_room(room_data, i)
            if room:
                rooms.append(room)
            else:
                logger.warning("Failed to parse room %d: %s", i, room_data)

        # Log scale detection results
        if scale_detection and scale_detection.pixels_per_meter:
            logger.info(
                "Scale detected: %s (%.2f px/m, confidence: %s)",
                scale_detection.detected_scale,
                scale_detection.pixels_per_meter,
                scale_detection.confidence,
            )
        else:
            logger.warning("No scale detected from floor plan")

        return FloorPlanAnalysis(
            scale_detection=scale_detection,
            detected_scale=data.get("detected_scale"),
            page_dimensions={"width_px": width, "height_px": height},
            elements=[],  # Elements come from color detection, not JSON
            rooms=rooms,
            processing_notes=data.get("processing_notes", []),
        )

    def _extract_json(self, text: str) -> str:
        """Extract JSON from response text."""
        # Try to find JSON in markdown code blocks
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if json_match:
            return json_match.group(1).strip()

        # Try to find raw JSON object
        brace_match = re.search(r"\{[\s\S]*\}", text)
        if brace_match:
            return brace_match.group(0)

        return text.strip()

    def _parse_scale_detection(self, scale_data: dict) -> Optional[ScaleDetection]:
        """Parse scale detection data from Gemini's response."""
        if not scale_data:
            return None

        try:
            ref_measurements = []
            for ref in scale_data.get("reference_measurements", []):
                if isinstance(ref, dict):
                    ref_measurements.append(ReferenceMeasurement(
                        label=ref.get("label"),
                        value_text=ref.get("value_text"),
                        value_meters=ref.get("value_meters"),
                        pixel_distance=ref.get("pixel_distance"),
                    ))

            inferred = None
            inf_data = scale_data.get("inferred_dimensions")
            if inf_data and isinstance(inf_data, dict):
                inferred = InferredDimensions(
                    total_width_m=inf_data.get("total_width_m"),
                    total_height_m=inf_data.get("total_height_m"),
                    total_area_sqm=inf_data.get("total_area_sqm"),
                )

            return ScaleDetection(
                detected_scale=scale_data.get("detected_scale"),
                pixels_per_meter=scale_data.get("pixels_per_meter"),
                confidence=scale_data.get("confidence", "low"),
                measurement_source=scale_data.get("measurement_source"),
                unit_system=scale_data.get("unit_system", "metric"),
                reference_measurements=ref_measurements,
                inferred_dimensions=inferred,
            )

        except Exception as e:
            logger.warning("Failed to parse scale detection: %s", e)
            return None

    def _parse_room(self, room_data: dict, index: int) -> Optional[RoomInfo]:
        """Parse a single room from the JSON data."""
        try:
            boundary = room_data.get("boundary_polygon", [])
            if not boundary or len(boundary) < 3:
                return None

            room_type_str = room_data.get("type", "UNKNOWN").upper()
            try:
                room_type = RoomType(f"room_{room_type_str.lower()}")
            except ValueError:
                type_mapping = {
                    "LIVING": RoomType.LIVING,
                    "LIVING_ROOM": RoomType.LIVING,
                    "BEDROOM": RoomType.BEDROOM,
                    "BATHROOM": RoomType.BATHROOM,
                    "KITCHEN": RoomType.KITCHEN,
                    "GARAGE": RoomType.GARAGE,
                    "OUTDOOR": RoomType.OUTDOOR,
                    "HALLWAY": RoomType.HALLWAY,
                    "LAUNDRY": RoomType.LAUNDRY,
                    "DINING": RoomType.DINING,
                    "STUDY": RoomType.STUDY,
                }
                room_type = type_mapping.get(room_type_str, RoomType.UNKNOWN)

            dimensions = None
            dims_data = room_data.get("dimensions_m")
            if dims_data and isinstance(dims_data, dict):
                dimensions = RoomDimensions(
                    width=dims_data.get("width"),
                    length=dims_data.get("length"),
                )

            return RoomInfo(
                id=room_data.get("id", f"room_{index:03d}"),
                type=room_type,
                boundary_polygon=boundary,
                area_sqm=room_data.get("area_sqm"),
                dimensions_m=dimensions,
                name=room_data.get("name"),
            )

        except Exception as e:
            logger.warning("Failed to parse room %d: %s", index, e)
            return None


def extract_walls_from_semantic_image(
    semantic_image: np.ndarray,
    tolerance: int = 25,  # Deprecated - kept for backward compatibility
    scale_px_per_m: float = 100.0,  # Scale for adaptive thresholds
) -> list[tuple[int, int, int, int, int]]:
    """
    Extract wall segments from a color-coded semantic image.

    Uses strict TRUE RED thresholds optimized for Gemini Pro output:
    - Gemini Pro produces reds like RGB(248,10,8), RGB(199,25,24)
    - We detect: R>150, G<150, B<150, R-G>50, R-B>50

    Pipeline (Graph-based Approach 7):
    1. Extract TRUE red wall pixels (red must strongly dominate)
    2. Skeletonization to get wall centerlines
    3. Graph construction (endpoints, junctions)
    4. Path extraction and corner detection (Douglas-Peucker)
    5. Force H/V alignment, merge collinear, snap corners

    Args:
        semantic_image: BGR image with semantic colors from Gemini Pro
        tolerance: Deprecated, kept for backward compatibility
        scale_px_per_m: Pixels per meter for scale-aware thresholds

    Returns:
        List of wall segments as (x1, y1, x2, y2, thickness)
    """
    # =========================================================================
    # TRUE RED DETECTION FOR GEMINI PRO OUTPUT
    # =========================================================================
    # Gemini Pro produces reds like RGB(248,10,8), RGB(199,25,24) - not pure 255,0,0.
    # We use strict thresholds to detect TRUE red walls:
    #   - R > 150 (high red)
    #   - G < 150, B < 150 (low green and blue)
    #   - R-G > 50, R-B > 50 (red must STRONGLY dominate)
    # =========================================================================
    b, g, r = cv2.split(semantic_image)

    # Convert to int16 to avoid overflow in subtraction
    r_int = r.astype(np.int16)
    g_int = g.astype(np.int16)
    b_int = b.astype(np.int16)

    # Create mask: R>150, G<150, B<150, R-G>50, R-B>50
    wall_mask = (
        (r > 150) &
        (g < 150) &
        (b < 150) &
        ((r_int - g_int) > 50) &
        ((r_int - b_int) > 50)
    ).astype(np.uint8) * 255

    red_pixel_count = np.count_nonzero(wall_mask)
    logger.info(
        "Wall mask: %d pixels detected as red (R>150, G<150, B<150, R-G>50, R-B>50)",
        red_pixel_count,
    )

    if red_pixel_count == 0:
        logger.warning("No red wall pixels found in semantic image")
        return []

    # =========================================================================
    # GRAPH-BASED WALL EXTRACTION (Approach 7)
    # =========================================================================
    # Uses skeleton-based approach with corner detection:
    # 1. Morphological cleanup
    # 2. Skeletonization to get wall centerlines
    # 3. Graph construction (endpoints, junctions)
    # 4. Path extraction between nodes
    # 5. Corner detection using Douglas-Peucker
    # 6. Force H/V alignment (skip diagonals)
    # 7. Merge collinear segments
    # 8. Extend and snap corners for clean joins
    # =========================================================================

    wall_segments = _extract_wall_segments_from_mask(wall_mask)

    if not wall_segments:
        logger.warning("No wall segments found by graph-based extraction")
        return []

    # Convert WallSegment objects to tuples (x1, y1, x2, y2, thickness)
    walls = []
    for seg in wall_segments:
        walls.append((
            int(seg.x1),
            int(seg.y1),
            int(seg.x2),
            int(seg.y2),
            int(seg.thickness),
        ))

    logger.info("Extracted %d wall segments using graph-based approach", len(walls))

    return walls


def _snap_polygon_to_axes(contour: np.ndarray, angle_threshold: float = 15.0) -> list[tuple[int, int]]:
    """Snap polygon edges to axis-aligned (horizontal/vertical) where close.

    This creates clean orthogonal walls from slightly-off-axis contours.

    Args:
        contour: OpenCV contour array (Nx1x2) - already simplified
        angle_threshold: Degrees threshold for snapping to 0/90/180/-90

    Returns:
        List of (x, y) tuples with snapped vertices
    """
    if len(contour) < 3:
        return []

    points = contour.reshape(-1, 2).astype(np.float64)
    n = len(points)

    # First pass: identify which edges should be horizontal or vertical
    edge_directions = []  # 'h' for horizontal, 'v' for vertical, None for diagonal
    for i in range(n):
        p1 = points[i]
        p2 = points[(i + 1) % n]
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]

        if abs(dx) < 1 and abs(dy) < 1:
            edge_directions.append(None)
            continue

        angle = np.degrees(np.arctan2(abs(dy), abs(dx)))

        if angle < angle_threshold:
            edge_directions.append('h')  # Horizontal
        elif angle > (90 - angle_threshold):
            edge_directions.append('v')  # Vertical
        else:
            edge_directions.append(None)  # Diagonal - keep as is

    # Second pass: snap vertices to create clean edges
    snapped = []
    for i in range(n):
        prev_edge = edge_directions[(i - 1) % n]
        curr_edge = edge_directions[i]
        p = points[i].copy()

        # If both adjacent edges are horizontal, snap Y to average
        # If both are vertical, snap X to average
        # If one is H and one is V, this is a corner - snap both

        if prev_edge == 'h' and curr_edge == 'h':
            # Horizontal run - snap Y to neighbor average
            p_prev = points[(i - 1) % n]
            p_next = points[(i + 1) % n]
            p[1] = (p_prev[1] + p[1] + p_next[1]) / 3
        elif prev_edge == 'v' and curr_edge == 'v':
            # Vertical run - snap X to neighbor average
            p_prev = points[(i - 1) % n]
            p_next = points[(i + 1) % n]
            p[0] = (p_prev[0] + p[0] + p_next[0]) / 3
        elif prev_edge == 'h' and curr_edge == 'v':
            # Corner: H then V - snap this point's Y from prev, X from next
            p_prev = points[(i - 1) % n]
            p_next = points[(i + 1) % n]
            p[1] = p_prev[1]  # Match Y with previous (horizontal edge)
            p[0] = p_next[0]  # Match X with next (vertical edge)
        elif prev_edge == 'v' and curr_edge == 'h':
            # Corner: V then H - snap X from prev, Y from next
            p_prev = points[(i - 1) % n]
            p_next = points[(i + 1) % n]
            p[0] = p_prev[0]  # Match X with previous (vertical edge)
            p[1] = p_next[1]  # Match Y with next (horizontal edge)

        snapped.append((int(round(p[0])), int(round(p[1]))))

    # Remove duplicate consecutive points and tiny edges
    cleaned = []
    min_edge_length = 3  # Minimum edge length in pixels

    for i, pt in enumerate(snapped):
        if not cleaned:
            cleaned.append(pt)
        else:
            # Check distance from previous point
            prev = cleaned[-1]
            dist = ((pt[0] - prev[0])**2 + (pt[1] - prev[1])**2)**0.5
            if dist >= min_edge_length:
                cleaned.append(pt)

    # Check if last point is too close to first (would create tiny closing edge)
    if len(cleaned) > 2:
        first, last = cleaned[0], cleaned[-1]
        dist = ((first[0] - last[0])**2 + (first[1] - last[1])**2)**0.5
        if dist < min_edge_length:
            # Remove last point - polygon will close naturally
            cleaned.pop()

    # Verify polygon can form a valid closed shape (compute signed area)
    if len(cleaned) >= 3:
        area = 0.0
        n = len(cleaned)
        for i in range(n):
            j = (i + 1) % n
            area += cleaned[i][0] * cleaned[j][1]
            area -= cleaned[j][0] * cleaned[i][1]
        area = abs(area) / 2.0

        if area < 100:  # Minimum area in square pixels
            logger.warning("Polygon has very small area (%.1f px²), may be degenerate", area)

    return cleaned


def _smooth_contour_for_walls(
    contour: np.ndarray,
    epsilon_factor: float = 0.015,  # More aggressive simplification (was 0.002)
    angle_snap_threshold: float = 12.0,  # Wider threshold for snapping (was 5.0)
) -> np.ndarray:
    """Smooth a contour to remove pixel artifacts while preserving wall geometry.

    This function:
    1. Simplifies the contour using Douglas-Peucker algorithm
    2. Snaps near-horizontal and near-vertical segments to exact angles
    3. Removes tiny segments that create artifacts

    Args:
        contour: OpenCV contour array (Nx1x2)
        epsilon_factor: Simplification factor (multiplied by perimeter)
        angle_snap_threshold: Degrees threshold for snapping to axis

    Returns:
        Smoothed contour array
    """
    if len(contour) < 3:
        return contour

    # Step 1: Douglas-Peucker simplification
    # Use a small epsilon based on contour perimeter
    perimeter = cv2.arcLength(contour, closed=True)
    epsilon = epsilon_factor * perimeter
    simplified = cv2.approxPolyDP(contour, epsilon, closed=True)

    if len(simplified) < 3:
        return contour

    # Step 2: Snap segments to axis-aligned angles
    points = simplified.reshape(-1, 2).astype(np.float64)
    n = len(points)
    snapped_points = []

    for i in range(n):
        p1 = points[i]
        p2 = points[(i + 1) % n]

        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        length = np.sqrt(dx**2 + dy**2)

        if length < 1:
            snapped_points.append(p1)
            continue

        # Calculate angle
        angle_deg = np.degrees(np.arctan2(dy, dx))

        # Snap to 0, 90, 180, -90 degrees if close
        snap_angles = [0, 90, 180, -90, -180]
        for snap_angle in snap_angles:
            if abs(angle_deg - snap_angle) < angle_snap_threshold:
                # Snap this segment
                if abs(snap_angle) == 90:
                    # Vertical - keep X constant (use average)
                    avg_x = (p1[0] + p2[0]) / 2
                    p1 = np.array([avg_x, p1[1]])
                elif snap_angle == 0 or abs(snap_angle) == 180:
                    # Horizontal - keep Y constant (use average)
                    avg_y = (p1[1] + p2[1]) / 2
                    p1 = np.array([p1[0], avg_y])
                break

        snapped_points.append(p1)

    # Step 3: Remove duplicate/very close points
    cleaned_points = []
    min_dist = 8.0  # Minimum distance between points (increased to remove small artifacts)

    for i, pt in enumerate(snapped_points):
        if i == 0:
            cleaned_points.append(pt)
        else:
            prev = cleaned_points[-1]
            dist = np.sqrt((pt[0] - prev[0])**2 + (pt[1] - prev[1])**2)
            if dist >= min_dist:
                cleaned_points.append(pt)

    # Check last point against first
    if len(cleaned_points) > 2:
        first = cleaned_points[0]
        last = cleaned_points[-1]
        dist = np.sqrt((last[0] - first[0])**2 + (last[1] - first[1])**2)
        if dist < min_dist:
            cleaned_points.pop()

    if len(cleaned_points) < 3:
        return simplified

    # Convert back to contour format
    result = np.array(cleaned_points, dtype=np.int32).reshape(-1, 1, 2)
    return result


def extract_wall_contours_from_semantic_image(
    semantic_image: np.ndarray,
    min_area: int = 500,
    grid_snap: int = 10,
) -> list[dict]:
    """
    Extract wall segments from a semantic image using CENTERLINE approach.

    CENTERLINE APPROACH: Skeletonize wall mask to get centerlines, then use LSD
    to detect clean line segments. Walls are rendered with default thickness (110mm).

    This approach:
    1. Extract TRUE RED wall pixels from the semantic image
    2. Apply morphological cleanup
    3. Skeletonize to get single-pixel-wide centerlines
    4. Use LSD (Line Segment Detector) to find line segments
    5. Filter and merge segments into wall definitions
    6. Return wall segments with default thickness for 3D extrusion

    Args:
        semantic_image: BGR image with semantic colors from Gemini Pro
        min_area: Minimum contour area for initial mask (filters noise)
        grid_snap: Grid size for snapping endpoints to reduce artifacts

    Returns:
        List of wall segment dicts for 3D extrusion:
        - 'x1', 'y1': Start point
        - 'x2', 'y2': End point
        - 'thickness': Wall thickness (default 110mm)
        - 'is_outer': Always True for centerline segments
    """
    # Extract wall mask using TRUE RED thresholds
    b, g, r = cv2.split(semantic_image)
    r_int = r.astype(np.int16)
    g_int = g.astype(np.int16)
    b_int = b.astype(np.int16)

    wall_mask = (
        (r > 150) &
        (g < 150) &
        (b < 150) &
        ((r_int - g_int) > 50) &
        ((r_int - b_int) > 50)
    ).astype(np.uint8) * 255

    red_pixel_count = np.count_nonzero(wall_mask)
    logger.info("Wall mask: %d red pixels detected (before cleanup)", red_pixel_count)

    if red_pixel_count == 0:
        logger.warning("No red wall pixels found")
        return []

    # STEP 1: Morphological cleanup to fill gaps and remove noise
    kernel = np.ones((3, 3), np.uint8)
    wall_mask = cv2.morphologyEx(wall_mask, cv2.MORPH_CLOSE, kernel)
    wall_mask = cv2.morphologyEx(wall_mask, cv2.MORPH_OPEN, kernel)

    # STEP 1b: Adaptive erosion for thick filled walls
    # Detect if walls are thick (filled) by checking distance transform
    # Thick walls have high max distance values, thin lines have low values
    dist_transform = cv2.distanceTransform(wall_mask, cv2.DIST_L2, 5)
    max_dist = np.max(dist_transform)
    mean_dist = np.mean(dist_transform[wall_mask > 0]) if np.any(wall_mask > 0) else 0

    logger.info("Wall thickness analysis: max_dist=%.1f, mean_dist=%.1f", max_dist, mean_dist)

    # If walls are thick (mean distance > 5 pixels), apply erosion to thin them
    if mean_dist > 5:
        logger.info("Detected THICK filled walls - applying erosion")
        erode_kernel = np.ones((5, 5), np.uint8)
        iterations = max(1, int(mean_dist / 5))  # More erosion for thicker walls
        wall_mask = cv2.erode(wall_mask, erode_kernel, iterations=iterations)
        eroded_pixel_count = np.count_nonzero(wall_mask)
        logger.info("After erosion (%d iterations): %d pixels", iterations, eroded_pixel_count)

        if eroded_pixel_count == 0:
            logger.warning("Erosion removed all pixels - reverting to original mask")
            wall_mask = (
                (r > 150) &
                (g < 150) &
                (b < 150) &
                ((r_int - g_int) > 50) &
                ((r_int - b_int) > 50)
            ).astype(np.uint8) * 255
            wall_mask = cv2.morphologyEx(wall_mask, cv2.MORPH_CLOSE, kernel)
    else:
        logger.info("Detected THIN wall lines - no erosion needed")

    # STEP 2: Skeletonize to get centerlines
    try:
        from skimage.morphology import skeletonize
        skeleton = skeletonize(wall_mask > 0).astype(np.uint8) * 255
        logger.info("Skeletonization complete: %d skeleton pixels",
                    np.count_nonzero(skeleton))
    except ImportError:
        logger.error("skimage not available for skeletonization")
        return []

    if np.count_nonzero(skeleton) == 0:
        logger.warning("Skeletonization produced empty result")
        return []

    # STEP 2b: Fill small gaps in skeleton to reconnect broken lines
    # Dilate then skeletonize again to close small gaps at junctions
    gap_kernel = np.ones((3, 3), np.uint8)
    skeleton_dilated = cv2.dilate(skeleton, gap_kernel, iterations=2)
    skeleton_closed = cv2.morphologyEx(skeleton_dilated, cv2.MORPH_CLOSE, gap_kernel)
    # Re-skeletonize to get clean single-pixel lines
    skeleton = skeletonize(skeleton_closed > 0).astype(np.uint8) * 255
    logger.info("After gap-filling: %d skeleton pixels", np.count_nonzero(skeleton))

    # STEP 2c: Dilate skeleton slightly to help LSD detect continuous lines
    dilate_kernel = np.ones((2, 2), np.uint8)
    skeleton_dilated = cv2.dilate(skeleton, dilate_kernel, iterations=1)

    # STEP 3: LSD line detection on skeleton
    lsd = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD)
    lines, widths, prec, nfa = lsd.detect(skeleton_dilated)

    # Also use Hough lines as backup to catch segments LSD misses
    hough_lines = cv2.HoughLinesP(
        skeleton_dilated,
        rho=1,
        theta=np.pi/180,
        threshold=20,
        minLineLength=8,
        maxLineGap=5
    )

    all_lines = []
    if lines is not None:
        all_lines.extend(lines)
        logger.info("LSD detected %d line segments", len(lines))
    if hough_lines is not None:
        # Convert Hough format to LSD format
        for hl in hough_lines:
            all_lines.append(hl.reshape(1, 4).astype(np.float32))
        logger.info("Hough detected %d additional line segments", len(hough_lines))

    if len(all_lines) == 0:
        logger.warning("No lines detected on skeleton")
        return []

    logger.info("Total %d raw line segments from LSD + Hough", len(all_lines))
    lines = all_lines

    # STEP 4: Filter and process line segments
    wall_segments = []
    min_length = 8  # Low threshold to catch short wall segments

    for line in lines:
        x1, y1, x2, y2 = line[0]
        length = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)

        if length < min_length:
            continue

        # FORCE AXIS ALIGNMENT: Only keep H or V lines (within 10°), skip diagonals
        dx = x2 - x1
        dy = y2 - y1
        angle = np.degrees(np.arctan2(abs(dy), abs(dx)))

        if angle < 10:  # Nearly horizontal
            # Make exactly horizontal by averaging Y coordinates
            avg_y = (y1 + y2) / 2
            y1 = avg_y
            y2 = avg_y
        elif angle > 80:  # Nearly vertical
            # Make exactly vertical by averaging X coordinates
            avg_x = (x1 + x2) / 2
            x1 = avg_x
            x2 = avg_x
        else:
            # SKIP diagonal lines - floor plans should be rectilinear
            continue

        # Snap endpoints to grid to reduce jitter
        x1 = int(round(x1 / grid_snap) * grid_snap)
        y1 = int(round(y1 / grid_snap) * grid_snap)
        x2 = int(round(x2 / grid_snap) * grid_snap)
        y2 = int(round(y2 / grid_snap) * grid_snap)

        # Skip if snapping collapsed the segment
        if x1 == x2 and y1 == y2:
            continue

        # Recalculate length after alignment
        aligned_length = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)

        wall_segments.append({
            'x1': int(x1),
            'y1': int(y1),
            'x2': int(x2),
            'y2': int(y2),
            'thickness': 110.0,  # Default wall thickness in mm
            'is_outer': True,
            'length': float(aligned_length),
        })

    # STEP 5: Merge collinear segments (more aggressive for axis-aligned)
    wall_segments = _merge_collinear_segments(wall_segments, angle_threshold=5.0, distance_threshold=50.0)

    # STEP 6: Connect nearby endpoints
    wall_segments = _connect_segment_endpoints(wall_segments, threshold=grid_snap * 2)

    # STEP 7: Remove duplicate/overlapping segments
    wall_segments = _remove_overlapping_segments(wall_segments)

    # STEP 8: CRITICAL - Scan mask directly for wall runs that skeleton missed
    # This catches wall segments by directly analyzing the mask
    direct_segments = _scan_mask_for_wall_runs(wall_mask, wall_segments, grid_snap)
    if direct_segments:
        wall_segments.extend(direct_segments)
        wall_segments = _remove_overlapping_segments(wall_segments)
        logger.info("Added %d segments from direct mask scan", len(direct_segments))

    logger.info("Extracted %d wall segments via centerline approach", len(wall_segments))

    return wall_segments


def _merge_collinear_segments(
    segments: list[dict],
    angle_threshold: float = 10.0,
    distance_threshold: float = 30.0,
) -> list[dict]:
    """
    Merge collinear wall segments that are close together.

    This reduces fragmentation from the skeleton/LSD process.

    Args:
        segments: List of wall segment dicts
        angle_threshold: Max angle difference (degrees) to consider collinear
        distance_threshold: Max gap between segment endpoints to merge

    Returns:
        List of merged wall segments
    """
    if len(segments) <= 1:
        return segments

    # Sort segments by angle for grouping
    def segment_angle(seg):
        dx = seg['x2'] - seg['x1']
        dy = seg['y2'] - seg['y1']
        return np.degrees(np.arctan2(dy, dx)) % 180

    segments = sorted(segments, key=segment_angle)

    merged = []
    used = set()

    for i, seg_a in enumerate(segments):
        if i in used:
            continue

        angle_a = segment_angle(seg_a)
        current = dict(seg_a)  # Copy to modify
        used.add(i)

        # Try to extend with other collinear segments
        for j, seg_b in enumerate(segments):
            if j in used:
                continue

            angle_b = segment_angle(seg_b)

            # Check angle similarity (allow both same and opposite directions)
            angle_diff = min(abs(angle_a - angle_b), 180 - abs(angle_a - angle_b))
            if angle_diff > angle_threshold:
                continue

            # Check if endpoints are close enough to merge
            pts_a = [(current['x1'], current['y1']), (current['x2'], current['y2'])]
            pts_b = [(seg_b['x1'], seg_b['y1']), (seg_b['x2'], seg_b['y2'])]

            min_dist = float('inf')
            best_pair = None

            for ai, pa in enumerate(pts_a):
                for bi, pb in enumerate(pts_b):
                    dist = np.sqrt((pa[0] - pb[0])**2 + (pa[1] - pb[1])**2)
                    if dist < min_dist:
                        min_dist = dist
                        best_pair = (ai, bi)

            if min_dist <= distance_threshold and best_pair is not None:
                # Merge: extend current segment to include seg_b
                all_pts = pts_a + pts_b
                # Find the two points that are farthest apart
                max_dist = 0
                far_pts = None
                for pi, p1 in enumerate(all_pts):
                    for pj, p2 in enumerate(all_pts):
                        if pi >= pj:
                            continue
                        d = np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)
                        if d > max_dist:
                            max_dist = d
                            far_pts = (p1, p2)

                if far_pts:
                    current['x1'], current['y1'] = int(far_pts[0][0]), int(far_pts[0][1])
                    current['x2'], current['y2'] = int(far_pts[1][0]), int(far_pts[1][1])
                    current['length'] = max_dist
                    used.add(j)

        merged.append(current)

    return merged


def _connect_segment_endpoints(
    segments: list[dict],
    threshold: int = 20,
) -> list[dict]:
    """
    Connect wall segment endpoints that are close together.

    This ensures walls meet at corners (T-junctions and L-corners).

    Args:
        segments: List of wall segment dicts
        threshold: Max distance to connect endpoints

    Returns:
        List of segments with adjusted endpoints
    """
    if len(segments) <= 1:
        return segments

    # Build endpoint list
    endpoints = []
    for i, seg in enumerate(segments):
        endpoints.append((seg['x1'], seg['y1'], i, 'start'))
        endpoints.append((seg['x2'], seg['y2'], i, 'end'))

    # Find pairs to connect
    used_endpoints = set()
    connections = []

    for i, ep1 in enumerate(endpoints):
        if i in used_endpoints:
            continue

        for j, ep2 in enumerate(endpoints):
            if j <= i or j in used_endpoints:
                continue
            if ep1[2] == ep2[2]:  # Same segment
                continue

            dist = np.sqrt((ep1[0] - ep2[0])**2 + (ep1[1] - ep2[1])**2)
            if dist < threshold and dist > 0:
                meet_x = (ep1[0] + ep2[0]) // 2
                meet_y = (ep1[1] + ep2[1]) // 2
                connections.append((ep1, ep2, meet_x, meet_y))
                used_endpoints.add(i)
                used_endpoints.add(j)
                break

    # Apply connections
    for ep1, ep2, meet_x, meet_y in connections:
        seg1_idx, seg1_end = ep1[2], ep1[3]
        seg2_idx, seg2_end = ep2[2], ep2[3]

        if seg1_end == 'start':
            segments[seg1_idx]['x1'] = meet_x
            segments[seg1_idx]['y1'] = meet_y
        else:
            segments[seg1_idx]['x2'] = meet_x
            segments[seg1_idx]['y2'] = meet_y

        if seg2_end == 'start':
            segments[seg2_idx]['x1'] = meet_x
            segments[seg2_idx]['y1'] = meet_y
        else:
            segments[seg2_idx]['x2'] = meet_x
            segments[seg2_idx]['y2'] = meet_y

    logger.info("Connected %d endpoint pairs", len(connections))
    return segments


def _scan_mask_for_wall_runs(
    wall_mask: np.ndarray,
    existing_segments: list[dict],
    grid_snap: int = 10,
) -> list[dict]:
    """
    Scan the wall mask directly for horizontal and vertical wall runs.

    This catches walls that skeleton+LSD missed by directly analyzing
    the mask pixel by pixel.

    Args:
        wall_mask: Binary mask of wall pixels
        existing_segments: Already detected wall segments
        grid_snap: Grid size for snapping

    Returns:
        List of new wall segment dicts
    """
    h, w = wall_mask.shape
    new_segments = []
    min_run_length = 15  # Minimum pixels for a valid wall run

    # Helper to check if a segment already exists at this location
    def is_covered(x1, y1, x2, y2, is_horizontal):
        for seg in existing_segments + new_segments:
            sx1, sy1 = seg['x1'], seg['y1']
            sx2, sy2 = seg['x2'], seg['y2']

            if is_horizontal:
                # Check if existing horizontal segment overlaps
                if sy1 == sy2:  # Also horizontal
                    if abs(sy1 - y1) < 15:  # Same row (within tolerance)
                        # Check x overlap
                        min_x = min(x1, x2)
                        max_x = max(x1, x2)
                        seg_min = min(sx1, sx2)
                        seg_max = max(sx1, sx2)
                        overlap = max(0, min(max_x, seg_max) - max(min_x, seg_min))
                        if overlap > (max_x - min_x) * 0.5:
                            return True
            else:
                # Check if existing vertical segment overlaps
                if sx1 == sx2:  # Also vertical
                    if abs(sx1 - x1) < 15:  # Same column (within tolerance)
                        # Check y overlap
                        min_y = min(y1, y2)
                        max_y = max(y1, y2)
                        seg_min = min(sy1, sy2)
                        seg_max = max(sy1, sy2)
                        overlap = max(0, min(max_y, seg_max) - max(min_y, seg_min))
                        if overlap > (max_y - min_y) * 0.5:
                            return True
        return False

    # SCAN HORIZONTALLY - find horizontal wall runs
    for y in range(0, h, 3):  # Sample every 3rd row for speed
        in_run = False
        run_start = 0

        for x in range(w):
            pixel = wall_mask[y, x] > 0

            if pixel and not in_run:
                # Start of a new run
                in_run = True
                run_start = x
            elif not pixel and in_run:
                # End of run
                run_length = x - run_start
                if run_length >= min_run_length:
                    # Snap coordinates
                    x1 = int(round(run_start / grid_snap) * grid_snap)
                    x2 = int(round(x / grid_snap) * grid_snap)
                    y_snap = int(round(y / grid_snap) * grid_snap)

                    if x2 > x1 and not is_covered(x1, y_snap, x2, y_snap, True):
                        new_segments.append({
                            'x1': x1, 'y1': y_snap,
                            'x2': x2, 'y2': y_snap,
                            'thickness': 110.0,
                            'is_outer': True,
                            'length': float(x2 - x1),
                        })
                in_run = False

        # Handle run that extends to edge
        if in_run:
            run_length = w - run_start
            if run_length >= min_run_length:
                x1 = int(round(run_start / grid_snap) * grid_snap)
                x2 = int(round(w / grid_snap) * grid_snap)
                y_snap = int(round(y / grid_snap) * grid_snap)
                if x2 > x1 and not is_covered(x1, y_snap, x2, y_snap, True):
                    new_segments.append({
                        'x1': x1, 'y1': y_snap,
                        'x2': x2, 'y2': y_snap,
                        'thickness': 110.0,
                        'is_outer': True,
                        'length': float(x2 - x1),
                    })

    # SCAN VERTICALLY - find vertical wall runs
    for x in range(0, w, 3):  # Sample every 3rd column
        in_run = False
        run_start = 0

        for y in range(h):
            pixel = wall_mask[y, x] > 0

            if pixel and not in_run:
                in_run = True
                run_start = y
            elif not pixel and in_run:
                run_length = y - run_start
                if run_length >= min_run_length:
                    x_snap = int(round(x / grid_snap) * grid_snap)
                    y1 = int(round(run_start / grid_snap) * grid_snap)
                    y2 = int(round(y / grid_snap) * grid_snap)

                    if y2 > y1 and not is_covered(x_snap, y1, x_snap, y2, False):
                        new_segments.append({
                            'x1': x_snap, 'y1': y1,
                            'x2': x_snap, 'y2': y2,
                            'thickness': 110.0,
                            'is_outer': True,
                            'length': float(y2 - y1),
                        })
                in_run = False

        if in_run:
            run_length = h - run_start
            if run_length >= min_run_length:
                x_snap = int(round(x / grid_snap) * grid_snap)
                y1 = int(round(run_start / grid_snap) * grid_snap)
                y2 = int(round(h / grid_snap) * grid_snap)
                if y2 > y1 and not is_covered(x_snap, y1, x_snap, y2, False):
                    new_segments.append({
                        'x1': x_snap, 'y1': y1,
                        'x2': x_snap, 'y2': y2,
                        'thickness': 110.0,
                        'is_outer': True,
                        'length': float(y2 - y1),
                    })

    logger.info("Direct mask scan found %d additional segments", len(new_segments))
    return new_segments


def _ensure_all_components_covered(
    wall_mask: np.ndarray,
    existing_segments: list[dict],
    grid_snap: int = 10,
) -> list[dict]:
    """
    Ensure EVERY connected component in the wall mask has at least one segment.

    This is the critical step that catches all wall regions missed by skeleton+LSD.
    For each connected component, check if any existing segment passes through it.
    If not, create a new segment from the component's oriented bounding box.

    Args:
        wall_mask: Binary mask of wall pixels
        existing_segments: Already detected wall segments
        grid_snap: Grid size for snapping endpoints

    Returns:
        List of new wall segment dicts for uncovered components
    """
    # Find connected components
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(
        wall_mask, connectivity=8
    )

    new_segments = []
    covered_count = 0
    uncovered_count = 0

    for label in range(1, num_labels):  # Skip background (0)
        area = stats[label, cv2.CC_STAT_AREA]

        # Skip tiny noise
        if area < 20:
            continue

        # Get component bounding box
        x = stats[label, cv2.CC_STAT_LEFT]
        y = stats[label, cv2.CC_STAT_TOP]
        w = stats[label, cv2.CC_STAT_WIDTH]
        h = stats[label, cv2.CC_STAT_HEIGHT]
        cx, cy = centroids[label]

        # Check if any existing segment covers this component
        is_covered = False
        for seg in existing_segments:
            # Check if segment passes through or near this component's bounding box
            x1, y1, x2, y2 = seg['x1'], seg['y1'], seg['x2'], seg['y2']

            # Expand bbox slightly for tolerance
            margin = 15
            x_min, x_max = x - margin, x + w + margin
            y_min, y_max = y - margin, y + h + margin

            # Check if segment intersects the bounding box
            # A segment intersects if at least one endpoint is inside, or the line crosses
            p1_inside = x_min <= x1 <= x_max and y_min <= y1 <= y_max
            p2_inside = x_min <= x2 <= x_max and y_min <= y2 <= y_max

            if p1_inside or p2_inside:
                is_covered = True
                break

            # Also check if the segment line passes through the bbox
            # Simple check: if segment's extent overlaps with bbox
            seg_x_min, seg_x_max = min(x1, x2), max(x1, x2)
            seg_y_min, seg_y_max = min(y1, y2), max(y1, y2)

            x_overlap = seg_x_min <= x_max and seg_x_max >= x_min
            y_overlap = seg_y_min <= y_max and seg_y_max >= y_min

            if x_overlap and y_overlap:
                # More precise check - is segment centroid near component centroid?
                seg_cx = (x1 + x2) / 2
                seg_cy = (y1 + y2) / 2
                dist = np.sqrt((seg_cx - cx)**2 + (seg_cy - cy)**2)
                if dist < max(w, h) * 0.7:
                    is_covered = True
                    break

        if is_covered:
            covered_count += 1
            continue

        uncovered_count += 1

        # This component needs a segment - create one from its shape
        region_mask = (labels == label).astype(np.uint8) * 255
        contours, _ = cv2.findContours(region_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue

        contour = contours[0]
        rect = cv2.minAreaRect(contour)
        center, (width, height), angle = rect

        if width < 2 or height < 2:
            continue

        # Get endpoints along the longer axis
        if width > height:
            length = width
        else:
            length = height
            angle += 90

        angle_rad = np.radians(angle)
        half_len = length / 2
        dx = half_len * np.cos(angle_rad)
        dy = half_len * np.sin(angle_rad)

        x1 = center[0] - dx
        y1 = center[1] - dy
        x2 = center[0] + dx
        y2 = center[1] + dy

        # Force axis alignment
        actual_angle = abs(angle) % 180
        if actual_angle < 15 or actual_angle > 165:  # Horizontal
            avg_y = (y1 + y2) / 2
            y1, y2 = avg_y, avg_y
        elif 75 < actual_angle < 105:  # Vertical
            avg_x = (x1 + x2) / 2
            x1, x2 = avg_x, avg_x
        else:
            # For diagonal components, create H and V segments if needed
            # Use the component's bbox to determine orientation
            if w > h:  # Wider than tall - horizontal segment
                x1, x2 = x, x + w
                y1 = y2 = y + h / 2
            else:  # Taller than wide - vertical segment
                y1, y2 = y, y + h
                x1 = x2 = x + w / 2

        # Snap to grid
        x1 = int(round(x1 / grid_snap) * grid_snap)
        y1 = int(round(y1 / grid_snap) * grid_snap)
        x2 = int(round(x2 / grid_snap) * grid_snap)
        y2 = int(round(y2 / grid_snap) * grid_snap)

        if x1 == x2 and y1 == y2:
            continue

        seg_length = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
        if seg_length >= 5:  # Very low threshold
            new_segments.append({
                'x1': int(x1),
                'y1': int(y1),
                'x2': int(x2),
                'y2': int(y2),
                'thickness': 110.0,
                'is_outer': True,
                'length': float(seg_length),
            })

    logger.info("Component coverage: %d covered, %d uncovered (added %d new segments)",
                covered_count, uncovered_count, len(new_segments))

    return new_segments


def _detect_isolated_wall_regions(
    wall_mask: np.ndarray,
    existing_segments: list[dict],
    grid_snap: int = 10,
) -> list[dict]:
    """
    Detect wall regions that weren't captured by skeleton+line detection.

    Finds connected components in the wall mask, checks if they have corresponding
    segments, and creates centerlines from isolated regions using minAreaRect.

    Args:
        wall_mask: Binary mask of wall pixels
        existing_segments: Already detected wall segments
        grid_snap: Grid size for snapping endpoints

    Returns:
        List of new wall segment dicts for isolated regions
    """
    # Find connected components
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(
        wall_mask, connectivity=8
    )

    new_segments = []

    for label in range(1, num_labels):  # Skip background (0)
        area = stats[label, cv2.CC_STAT_AREA]

        # Skip very small regions (noise) - lowered threshold
        if area < 30:
            continue

        # Get the region mask
        region_mask = (labels == label).astype(np.uint8) * 255

        # Find contour of this region
        contours, _ = cv2.findContours(region_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue

        contour = contours[0]

        # Get minimum area rectangle (oriented bounding box)
        rect = cv2.minAreaRect(contour)
        center, (width, height), angle = rect

        # Determine if this is a wall-like shape (elongated)
        if width < 3 or height < 3:
            continue

        aspect_ratio = max(width, height) / min(width, height)
        if aspect_ratio < 1.5:  # Lowered - allow slightly less elongated shapes
            continue

        # Calculate centerline from the rectangle
        # The longer dimension is the wall direction
        if width > height:
            length = width
            # Angle is already the rotation
        else:
            length = height
            angle += 90  # Rotate 90 degrees for the other axis

        # Convert angle to radians
        angle_rad = np.radians(angle)

        # Calculate endpoints of centerline
        half_len = length / 2
        cx, cy = center
        dx = half_len * np.cos(angle_rad)
        dy = half_len * np.sin(angle_rad)

        x1 = cx - dx
        y1 = cy - dy
        x2 = cx + dx
        y2 = cy + dy

        # STRICT axis alignment - ONLY accept nearly H or V walls
        actual_angle = abs(angle) % 180
        if actual_angle < 10 or actual_angle > 170:  # Nearly horizontal
            avg_y = (y1 + y2) / 2
            y1, y2 = avg_y, avg_y
        elif 80 < actual_angle < 100:  # Nearly vertical
            avg_x = (x1 + x2) / 2
            x1, x2 = avg_x, avg_x
        else:
            # SKIP diagonal walls - floor plans should be rectilinear
            continue

        # Snap to grid
        x1 = int(round(x1 / grid_snap) * grid_snap)
        y1 = int(round(y1 / grid_snap) * grid_snap)
        x2 = int(round(x2 / grid_snap) * grid_snap)
        y2 = int(round(y2 / grid_snap) * grid_snap)

        if x1 == x2 and y1 == y2:
            continue

        # Check if this segment already exists (within tolerance)
        is_duplicate = False
        for seg in existing_segments:
            # Check if centroids are close
            seg_cx = (seg['x1'] + seg['x2']) / 2
            seg_cy = (seg['y1'] + seg['y2']) / 2
            dist = np.sqrt((cx - seg_cx)**2 + (cy - seg_cy)**2)

            if dist < 30:  # Close enough to be the same wall
                is_duplicate = True
                break

        if not is_duplicate:
            seg_length = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
            if seg_length >= 8:  # Minimum length
                new_segments.append({
                    'x1': int(x1),
                    'y1': int(y1),
                    'x2': int(x2),
                    'y2': int(y2),
                    'thickness': 110.0,
                    'is_outer': True,
                    'length': float(seg_length),
                })

    return new_segments


def _remove_overlapping_segments(
    segments: list[dict],
    overlap_threshold: float = 0.7,
) -> list[dict]:
    """
    Remove segments that significantly overlap with longer segments.

    When two collinear segments overlap substantially, keep only the longer one.
    This prevents double-rendering of the same wall section.

    Args:
        segments: List of wall segment dicts
        overlap_threshold: Fraction of overlap to consider duplicate

    Returns:
        List of segments with overlaps removed
    """
    if len(segments) <= 1:
        return segments

    # Sort by length descending (keep longer segments)
    segments = sorted(segments, key=lambda s: s.get('length', 0), reverse=True)

    keep = []
    removed = set()

    for i, seg_a in enumerate(segments):
        if i in removed:
            continue

        x1a, y1a = seg_a['x1'], seg_a['y1']
        x2a, y2a = seg_a['x2'], seg_a['y2']
        len_a = seg_a.get('length', np.sqrt((x2a-x1a)**2 + (y2a-y1a)**2))

        # Check if this segment is parallel and overlapping with one we're keeping
        is_overlapping = False

        for j, seg_b in enumerate(keep):
            x1b, y1b = seg_b['x1'], seg_b['y1']
            x2b, y2b = seg_b['x2'], seg_b['y2']

            # Check if both are horizontal or both are vertical
            a_is_h = (y1a == y2a)
            a_is_v = (x1a == x2a)
            b_is_h = (y1b == y2b)
            b_is_v = (x1b == x2b)

            if a_is_h and b_is_h:
                # Both horizontal - check if same Y and overlapping X
                if abs(y1a - y1b) <= 10:  # Same horizontal line (within tolerance)
                    # Check X overlap
                    min_a, max_a = min(x1a, x2a), max(x1a, x2a)
                    min_b, max_b = min(x1b, x2b), max(x1b, x2b)
                    overlap = max(0, min(max_a, max_b) - max(min_a, min_b))
                    if overlap > len_a * overlap_threshold:
                        is_overlapping = True
                        break

            elif a_is_v and b_is_v:
                # Both vertical - check if same X and overlapping Y
                if abs(x1a - x1b) <= 10:  # Same vertical line (within tolerance)
                    # Check Y overlap
                    min_a, max_a = min(y1a, y2a), max(y1a, y2a)
                    min_b, max_b = min(y1b, y2b), max(y1b, y2b)
                    overlap = max(0, min(max_a, max_b) - max(min_a, min_b))
                    if overlap > len_a * overlap_threshold:
                        is_overlapping = True
                        break

        if not is_overlapping:
            keep.append(seg_a)
        else:
            removed.add(i)

    logger.info("Removed %d overlapping segments, kept %d", len(removed), len(keep))
    return keep


def extract_wall_boundaries_from_semantic_image(
    semantic_image: np.ndarray,
    scale_px_per_m: float = 100.0,
) -> list[dict]:
    """
    Extract wall boundaries (edge pairs) from a semantic image.

    This returns the EXACT wall geometry - no guessing of thickness.
    Each wall is defined by its two boundary edges, giving us the precise
    quadrilateral footprint to extrude into 3D.

    Args:
        semantic_image: BGR image with semantic colors from Gemini Pro
        scale_px_per_m: Pixels per meter for scale-aware thresholds

    Returns:
        List of wall boundary dicts with keys:
        - 'edge1': (x1, y1, x2, y2) - first edge
        - 'edge2': (x1, y1, x2, y2) - second edge (parallel, opposite side)
        - 'corners': [(x1,y1), (x2,y2), (x3,y3), (x4,y4)] - quad footprint
        - 'thickness': float - measured perpendicular distance between edges
    """
    # Get raw LSD edges
    edges = extract_walls_from_semantic_image(semantic_image, scale_px_per_m=scale_px_per_m)

    if not edges:
        return []

    # Find parallel edge pairs and create wall boundaries
    boundaries = _find_edge_pairs_as_boundaries(edges)

    logger.info("Found %d wall boundaries from %d edges", len(boundaries), len(edges))
    return boundaries


def _find_edge_pairs_as_boundaries(
    edges: list[tuple[int, int, int, int, int]],
    parallel_threshold: float = 0.95,
    distance_threshold: float = 50.0,
    length_ratio_threshold: float = 0.5,
) -> list[dict]:
    """
    Find parallel edge pairs and return them as wall boundaries.

    Instead of merging edges into centerlines, we keep both edges
    to define the exact wall footprint.

    Args:
        edges: List of edge segments (x1, y1, x2, y2, thickness) from LSD
        parallel_threshold: Min dot product for parallel detection
        distance_threshold: Max perpendicular distance between paired edges
        length_ratio_threshold: Min length ratio for matching edges

    Returns:
        List of wall boundary dicts
    """
    if not edges:
        return []

    boundaries = []
    used = set()

    # Pre-compute edge properties
    edge_props = []
    for i, (x1, y1, x2, y2, t) in enumerate(edges):
        dx = x2 - x1
        dy = y2 - y1
        length = np.sqrt(dx**2 + dy**2)
        if length < 1:
            edge_props.append(None)
            continue
        dir_x = dx / length
        dir_y = dy / length
        mid_x = (x1 + x2) / 2
        mid_y = (y1 + y2) / 2
        edge_props.append({
            'dir': (dir_x, dir_y),
            'length': length,
            'mid': (mid_x, mid_y),
        })

    # Find parallel pairs
    for i, (x1a, y1a, x2a, y2a, t1) in enumerate(edges):
        if i in used or edge_props[i] is None:
            continue

        prop_a = edge_props[i]
        best_match = None
        best_perp_dist = float('inf')

        for j, (x1b, y1b, x2b, y2b, t2) in enumerate(edges):
            if j <= i or j in used or edge_props[j] is None:
                continue

            prop_b = edge_props[j]

            # Check if parallel
            dot = abs(prop_a['dir'][0] * prop_b['dir'][0] +
                      prop_a['dir'][1] * prop_b['dir'][1])
            if dot < parallel_threshold:
                continue

            # Check length ratio
            len_ratio = min(prop_a['length'], prop_b['length']) / max(prop_a['length'], prop_b['length'])
            if len_ratio < length_ratio_threshold:
                continue

            # Calculate perpendicular distance
            to_mid_b = (prop_b['mid'][0] - x1a, prop_b['mid'][1] - y1a)
            perp_dist = abs(to_mid_b[0] * (-prop_a['dir'][1]) +
                            to_mid_b[1] * prop_a['dir'][0])

            if perp_dist < distance_threshold and perp_dist < best_perp_dist:
                # Check overlap
                proj_len = to_mid_b[0] * prop_a['dir'][0] + to_mid_b[1] * prop_a['dir'][1]
                if -prop_a['length'] * 0.5 < proj_len < prop_a['length'] * 1.5:
                    best_match = j
                    best_perp_dist = perp_dist

        if best_match is not None:
            j = best_match
            x1b, y1b, x2b, y2b, t2 = edges[j]

            # Align endpoints (check direction)
            dxa = x2a - x1a
            dya = y2a - y1a
            dxb = x2b - x1b
            dyb = y2b - y1b
            dot = dxa * dxb + dya * dyb

            if dot < 0:
                # Reverse edge B to align with A
                x1b, y1b, x2b, y2b = x2b, y2b, x1b, y1b

            # Create wall boundary with exact edge geometry
            # Corners form a quad: edge1_start -> edge1_end -> edge2_end -> edge2_start
            boundary = {
                'edge1': (x1a, y1a, x2a, y2a),
                'edge2': (x1b, y1b, x2b, y2b),
                'corners': [
                    (x1a, y1a),  # edge1 start
                    (x2a, y2a),  # edge1 end
                    (x2b, y2b),  # edge2 end
                    (x1b, y1b),  # edge2 start
                ],
                'thickness': best_perp_dist,
            }
            boundaries.append(boundary)
            used.add(i)
            used.add(j)

    # Handle unpaired edges - create thin wall boundaries from single edges
    for i, (x1, y1, x2, y2, thickness) in enumerate(edges):
        if i not in used and edge_props[i] is not None:
            # Create a thin wall from single edge using estimated thickness
            prop = edge_props[i]
            # Perpendicular offset
            perp_x = -prop['dir'][1] * (thickness / 2)
            perp_y = prop['dir'][0] * (thickness / 2)

            # Create synthetic second edge
            boundary = {
                'edge1': (x1, y1, x2, y2),
                'edge2': (
                    int(x1 + perp_x * 2), int(y1 + perp_y * 2),
                    int(x2 + perp_x * 2), int(y2 + perp_y * 2)
                ),
                'corners': [
                    (x1, y1),
                    (x2, y2),
                    (int(x2 + perp_x * 2), int(y2 + perp_y * 2)),
                    (int(x1 + perp_x * 2), int(y1 + perp_y * 2)),
                ],
                'thickness': thickness,
                'is_single_edge': True,  # Flag for single-edge walls
            }
            boundaries.append(boundary)

    logger.info(
        "Edge pairing: %d paired boundaries, %d single-edge boundaries",
        len([b for b in boundaries if not b.get('is_single_edge')]),
        len([b for b in boundaries if b.get('is_single_edge')]),
    )

    return boundaries


def _merge_edge_pairs_to_centerlines(
    edges: list[tuple[int, int, int, int, int]],
    parallel_threshold: float = 0.95,
    distance_threshold: float = 50.0,
    length_ratio_threshold: float = 0.5,
) -> list[tuple[int, int, int, int, int]]:
    """
    Merge parallel edge pairs into wall centerlines.

    LSD traces wall EDGES (both sides of each wall). This function finds
    parallel edge pairs that represent opposite sides of the same wall
    and merges them into single centerlines with measured thickness.

    Args:
        edges: List of edge segments (x1, y1, x2, y2, thickness) from LSD
        parallel_threshold: Min dot product for parallel detection (0.95 = ~18 degrees)
        distance_threshold: Max perpendicular distance to consider as same wall
        length_ratio_threshold: Min length ratio for matching edges

    Returns:
        List of wall centerlines (x1, y1, x2, y2, thickness)
    """
    if not edges:
        return []

    centerlines = []
    used = set()

    # Pre-compute edge properties
    edge_props = []
    for i, (x1, y1, x2, y2, t) in enumerate(edges):
        dx = x2 - x1
        dy = y2 - y1
        length = np.sqrt(dx**2 + dy**2)
        if length < 1:
            edge_props.append(None)
            continue
        # Normalized direction
        dir_x = dx / length
        dir_y = dy / length
        # Midpoint
        mid_x = (x1 + x2) / 2
        mid_y = (y1 + y2) / 2
        edge_props.append({
            'dir': (dir_x, dir_y),
            'length': length,
            'mid': (mid_x, mid_y),
        })

    # Find parallel pairs
    for i, (x1a, y1a, x2a, y2a, t1) in enumerate(edges):
        if i in used or edge_props[i] is None:
            continue

        prop_a = edge_props[i]
        best_match = None
        best_perp_dist = float('inf')

        for j, (x1b, y1b, x2b, y2b, t2) in enumerate(edges):
            if j <= i or j in used or edge_props[j] is None:
                continue

            prop_b = edge_props[j]

            # Check if parallel (dot product close to 1 or -1)
            dot = abs(prop_a['dir'][0] * prop_b['dir'][0] +
                      prop_a['dir'][1] * prop_b['dir'][1])
            if dot < parallel_threshold:
                continue

            # Check length ratio
            len_ratio = min(prop_a['length'], prop_b['length']) / max(prop_a['length'], prop_b['length'])
            if len_ratio < length_ratio_threshold:
                continue

            # Calculate perpendicular distance
            # Vector from A start to B midpoint
            to_mid_b = (prop_b['mid'][0] - x1a, prop_b['mid'][1] - y1a)
            # Perpendicular component (cross product magnitude)
            perp_dist = abs(to_mid_b[0] * (-prop_a['dir'][1]) +
                            to_mid_b[1] * prop_a['dir'][0])

            if perp_dist < distance_threshold and perp_dist < best_perp_dist:
                # Check that the edges overlap along their length
                # Project B's midpoint onto A's line
                proj_len = to_mid_b[0] * prop_a['dir'][0] + to_mid_b[1] * prop_a['dir'][1]
                # Check if projection is within reasonable range of A's length
                if -prop_a['length'] * 0.5 < proj_len < prop_a['length'] * 1.5:
                    best_match = j
                    best_perp_dist = perp_dist

        if best_match is not None:
            j = best_match
            x1b, y1b, x2b, y2b, t2 = edges[j]

            # Align endpoints (check if same or opposite direction)
            dxa = x2a - x1a
            dya = y2a - y1a
            dxb = x2b - x1b
            dyb = y2b - y1b
            dot = dxa * dxb + dya * dyb

            if dot < 0:
                # Reverse edge B to align with A
                x1b, y1b, x2b, y2b = x2b, y2b, x1b, y1b

            # Compute centerline as average of the two edges
            cx1 = int((x1a + x1b) / 2)
            cy1 = int((y1a + y1b) / 2)
            cx2 = int((x2a + x2b) / 2)
            cy2 = int((y2a + y2b) / 2)

            # Thickness is the perpendicular distance between edges
            thickness = max(int(best_perp_dist), 6)

            centerlines.append((cx1, cy1, cx2, cy2, thickness))
            used.add(i)
            used.add(j)

    # Add unpaired edges as centerlines (corners, ends, single-sided walls)
    # These might be genuine single edges or unmatched segments
    for i, edge in enumerate(edges):
        if i not in used and edge_props[i] is not None:
            # Use the edge as-is with its estimated thickness
            centerlines.append(edge)

    logger.info(
        "Edge merging: %d pairs merged, %d unpaired edges kept",
        len([i for i in range(len(edges)) if i in used]) // 2,
        len(edges) - len(used)
    )

    return centerlines


def _snap_to_axis(
    walls: list[tuple[int, int, int, int, int]],
    angle_threshold: float = 10.0,
) -> list[tuple[int, int, int, int, int]]:
    """
    Snap nearly-horizontal and nearly-vertical lines to exact 90 degrees.

    Args:
        walls: List of wall tuples (x1, y1, x2, y2, thickness)
        angle_threshold: Maximum angle deviation (degrees) to snap

    Returns:
        List of walls with lines snapped to horizontal/vertical
    """
    snapped = []

    for x1, y1, x2, y2, thickness in walls:
        dx = x2 - x1
        dy = y2 - y1

        # Calculate angle from horizontal (0-90 degrees)
        angle = np.degrees(np.arctan2(abs(dy), abs(dx)))

        if angle < angle_threshold:
            # Nearly horizontal - snap to horizontal (same y)
            y_avg = (y1 + y2) // 2
            snapped.append((x1, y_avg, x2, y_avg, thickness))
        elif angle > (90 - angle_threshold):
            # Nearly vertical - snap to vertical (same x)
            x_avg = (x1 + x2) // 2
            snapped.append((x_avg, y1, x_avg, y2, thickness))
        else:
            # Diagonal - keep as is (might be stairs, angled walls, etc.)
            snapped.append((x1, y1, x2, y2, thickness))

    return snapped


def _connect_wall_endpoints(
    walls: list[tuple[int, int, int, int, int]],
    threshold: int = 25,
) -> list[tuple[int, int, int, int, int]]:
    """
    Connect wall endpoints that are close to each other.

    This ensures walls meet at corners (T-junctions and L-corners)
    even when the skeletonization produced slightly disconnected segments.

    Args:
        walls: List of wall tuples (x1, y1, x2, y2, thickness)
        threshold: Maximum distance (px) to connect endpoints

    Returns:
        List of walls with endpoints extended to meet at common points
    """
    if len(walls) <= 1:
        return walls

    # Convert to mutable list of lists for easier modification
    walls_list = [list(w) for w in walls]

    # Build endpoint index: (x, y, wall_idx, 'start'|'end')
    endpoints = []
    for i, (x1, y1, x2, y2, _) in enumerate(walls_list):
        endpoints.append((x1, y1, i, 'start'))
        endpoints.append((x2, y2, i, 'end'))

    # Find pairs of endpoints that should connect
    connections = []
    used_endpoints = set()

    for i, ep1 in enumerate(endpoints):
        if i in used_endpoints:
            continue

        for j, ep2 in enumerate(endpoints):
            if j <= i or j in used_endpoints:
                continue
            if ep1[2] == ep2[2]:  # Same wall - skip
                continue

            # Calculate distance
            dist = np.sqrt((ep1[0] - ep2[0])**2 + (ep1[1] - ep2[1])**2)
            if dist < threshold and dist > 0:
                # Calculate meeting point (midpoint)
                meet_x = (ep1[0] + ep2[0]) // 2
                meet_y = (ep1[1] + ep2[1]) // 2
                connections.append((ep1, ep2, meet_x, meet_y))
                used_endpoints.add(i)
                used_endpoints.add(j)
                break  # Each endpoint connects to at most one other

    # Apply connections - extend wall endpoints to meeting points
    for ep1, ep2, meet_x, meet_y in connections:
        wall1_idx = ep1[2]
        wall1_end = ep1[3]
        wall2_idx = ep2[2]
        wall2_end = ep2[3]

        # Update wall 1
        if wall1_end == 'start':
            walls_list[wall1_idx][0] = meet_x
            walls_list[wall1_idx][1] = meet_y
        else:
            walls_list[wall1_idx][2] = meet_x
            walls_list[wall1_idx][3] = meet_y

        # Update wall 2
        if wall2_end == 'start':
            walls_list[wall2_idx][0] = meet_x
            walls_list[wall2_idx][1] = meet_y
        else:
            walls_list[wall2_idx][2] = meet_x
            walls_list[wall2_idx][3] = meet_y

    logger.info("Connected %d wall endpoint pairs", len(connections))

    # Convert back to tuples
    return [tuple(w) for w in walls_list]


def extract_elements_by_color(
    semantic_image: np.ndarray,
    element_type: str,
    tolerance: int = 20,
) -> list[dict]:
    """
    Extract elements of a specific type from the semantic image by color.

    Args:
        semantic_image: BGR semantic image
        element_type: Type of element to extract (e.g., 'window', 'toilet')
        tolerance: Color matching tolerance

    Returns:
        List of element dictionaries with bounding boxes
    """
    color_rgb = SEMANTIC_COLOR_PALETTE.get(element_type)
    if not color_rgb:
        return []

    # Convert RGB to BGR for OpenCV
    color_bgr = (color_rgb[2], color_rgb[1], color_rgb[0])

    # Create mask for this color
    lower = np.array([max(0, c - tolerance) for c in color_bgr], dtype=np.uint8)
    upper = np.array([min(255, c + tolerance) for c in color_bgr], dtype=np.uint8)
    mask = cv2.inRange(semantic_image, lower, upper)

    # Find contours
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    elements = []
    for i, contour in enumerate(contours):
        x, y, w, h = cv2.boundingRect(contour)
        if w > 5 and h > 5:  # Filter tiny detections
            elements.append({
                "id": f"{element_type}_{i:03d}",
                "type": element_type,
                "bbox": {"x": x, "y": y, "width": w, "height": h},
                "area_px": cv2.contourArea(contour),
            })

    return elements
