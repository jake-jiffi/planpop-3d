"""
Tests for the Gemini-powered semantic floor plan preprocessing pipeline.

These tests verify:
- Color palette correctness
- Semantic image rendering
- Element extraction by color
- Wall mask combination modes
- Mesh generation with semantic elements
- Fallback to CubiCasa5K when Gemini fails
"""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest

from app.models.schemas import WallSegment, ScaleInfo, ScaleConfidence
from app.models.semantic_schemas import (
    SemanticElement,
    FloorPlanAnalysis,
    RoomInfo,
    RoomType,
)
from app.services.semantic_colors import (
    SEMANTIC_COLOR_PALETTE,
    RGB_TO_ELEMENT,
    ELEMENT_HEIGHTS,
    ELEMENT_BASE_HEIGHTS,
    STRUCTURAL_ELEMENTS,
    OPENING_ELEMENTS,
    get_element_by_color,
    get_color_for_element,
    get_height_for_element,
    get_base_height_for_element,
    is_structural_element,
    is_opening_element,
)


class TestSemanticColors:
    """Test the semantic color palette and utilities."""

    def test_palette_has_all_structural_elements(self):
        """All structural elements have defined colors."""
        for element in STRUCTURAL_ELEMENTS:
            assert element in SEMANTIC_COLOR_PALETTE
            color = SEMANTIC_COLOR_PALETTE[element]
            assert isinstance(color, tuple)
            assert len(color) == 3
            assert all(0 <= c <= 255 for c in color)

    def test_palette_has_all_opening_elements(self):
        """All opening elements have defined colors."""
        for element in OPENING_ELEMENTS:
            assert element in SEMANTIC_COLOR_PALETTE
            color = SEMANTIC_COLOR_PALETTE[element]
            assert isinstance(color, tuple)
            assert len(color) == 3

    def test_rgb_to_element_reverse_lookup(self):
        """Reverse lookup maps colors back to a valid element type."""
        # With simplified colors, multiple elements share the same color
        # e.g., all walls are (255, 0, 0), all doors are (0, 0, 255)
        for color, element_type in RGB_TO_ELEMENT.items():
            assert element_type in SEMANTIC_COLOR_PALETTE

    def test_get_element_by_color_exact(self):
        """Exact color lookup returns a valid wall element."""
        color = SEMANTIC_COLOR_PALETTE["exterior_wall"]
        # All wall types share the same color, so any wall element is valid
        result = get_element_by_color(color)
        assert result in STRUCTURAL_ELEMENTS

    def test_get_element_by_color_with_tolerance(self):
        """Color lookup works with tolerance for compression artifacts."""
        color = SEMANTIC_COLOR_PALETTE["exterior_wall"]
        # Add small offset within tolerance
        offset_color = (color[0] + 3, color[1] - 2, color[2] + 1)
        result = get_element_by_color(offset_color, tolerance=5)
        # Should return any structural element since they share the same color
        assert result in STRUCTURAL_ELEMENTS

    def test_get_element_by_color_outside_tolerance(self):
        """Color lookup returns None when outside tolerance."""
        color = SEMANTIC_COLOR_PALETTE["exterior_wall"]
        # Add large offset outside tolerance
        offset_color = (color[0] + 10, color[1] - 10, color[2] + 10)
        assert get_element_by_color(offset_color, tolerance=5) is None

    def test_get_color_for_element(self):
        """Get color by element type."""
        color = get_color_for_element("exterior_wall")
        assert color == SEMANTIC_COLOR_PALETTE["exterior_wall"]

    def test_get_color_for_nonexistent_element(self):
        """Get color returns None for unknown element."""
        assert get_color_for_element("nonexistent") is None

    def test_element_heights_defined(self):
        """All structural elements have heights defined."""
        for element in STRUCTURAL_ELEMENTS:
            assert element in ELEMENT_HEIGHTS
            height = ELEMENT_HEIGHTS[element]
            assert height > 0

    def test_get_height_for_element(self):
        """Get height works for known elements."""
        height = get_height_for_element("exterior_wall")
        assert height == 2700

    def test_get_height_for_element_default(self):
        """Get height returns default for unknown elements."""
        height = get_height_for_element("unknown_element", default=999)
        assert height == 999

    def test_window_base_height(self):
        """Windows have correct sill height."""
        base = get_base_height_for_element("window")
        assert base == 900  # Standard window sill height

    def test_door_base_height(self):
        """Doors start at floor level."""
        base = get_base_height_for_element("hinged_door")
        assert base == 0

    def test_is_structural_element(self):
        """Check structural element classification."""
        assert is_structural_element("exterior_wall")
        assert is_structural_element("interior_wall")
        assert not is_structural_element("window")
        assert not is_structural_element("sofa")

    def test_is_opening_element(self):
        """Check opening element classification."""
        assert is_opening_element("window")
        assert is_opening_element("sliding_door")
        assert not is_opening_element("exterior_wall")
        assert not is_opening_element("toilet")

    def test_color_uniqueness(self):
        """Colors are simplified to pure RGB for reliable detection."""
        colors = list(SEMANTIC_COLOR_PALETTE.values())
        unique_colors = set(colors)
        # With the simplified palette, we intentionally have duplicates:
        # - All walls share pure red (255, 0, 0)
        # - All doors share pure blue (0, 0, 255)
        # - Windows/scale_bar share magenta (255, 0, 255)
        # - Text annotations share green (0, 255, 0)
        # So we expect many fewer unique colors than total elements
        assert len(unique_colors) >= 30  # Still have variety for fixtures/furniture


class TestSemanticWallExtractor:
    """Test element extraction from semantic images."""

    def test_extract_wall_mask_from_solid_color(self):
        """Extract wall mask from a solid red image."""
        from app.services.semantic_wall_extractor import extract_wall_mask_for_cubicasa

        # Create a 100x100 image with exterior wall color (pure red)
        # RGB(255, 0, 0) = BGR(0, 0, 255)
        wall_color_bgr = (0, 0, 255)  # BGR for OpenCV
        image = np.full((100, 100, 3), wall_color_bgr, dtype=np.uint8)

        mask = extract_wall_mask_for_cubicasa(image, tolerance=15)

        # Most pixels should be wall
        wall_pixels = np.count_nonzero(mask)
        assert wall_pixels > 9000  # >90% should be wall

    def test_extract_wall_mask_from_empty_image(self):
        """Empty white image produces no wall mask."""
        from app.services.semantic_wall_extractor import extract_wall_mask_for_cubicasa

        # White image (background)
        image = np.full((100, 100, 3), 255, dtype=np.uint8)

        mask = extract_wall_mask_for_cubicasa(image, tolerance=5)

        # Should be empty
        wall_pixels = np.count_nonzero(mask)
        assert wall_pixels == 0

    def test_combine_masks_intersection(self):
        """Intersection mode keeps only pixels both masks agree on."""
        from app.services.semantic_wall_extractor import combine_semantic_with_cubicasa_mask

        # Create two masks with partial overlap
        mask1 = np.zeros((100, 100), dtype=np.uint8)
        mask1[20:80, 20:80] = 255  # Square in the middle

        mask2 = np.zeros((100, 100), dtype=np.uint8)
        mask2[40:100, 40:100] = 255  # Square offset to bottom-right

        combined = combine_semantic_with_cubicasa_mask(mask1, mask2, mode="intersection")

        # Intersection should be smaller than either input
        combined_pixels = np.count_nonzero(combined)
        mask1_pixels = np.count_nonzero(mask1)
        mask2_pixels = np.count_nonzero(mask2)

        assert combined_pixels < mask1_pixels
        assert combined_pixels < mask2_pixels
        assert combined_pixels > 0  # Should have some overlap

    def test_combine_masks_union(self):
        """Union mode keeps pixels from either mask."""
        from app.services.semantic_wall_extractor import combine_semantic_with_cubicasa_mask

        # Create two non-overlapping masks
        mask1 = np.zeros((100, 100), dtype=np.uint8)
        mask1[10:30, 10:30] = 255  # Top-left square

        mask2 = np.zeros((100, 100), dtype=np.uint8)
        mask2[70:90, 70:90] = 255  # Bottom-right square

        combined = combine_semantic_with_cubicasa_mask(mask1, mask2, mode="union")

        # Union should include both squares
        combined_pixels = np.count_nonzero(combined)
        mask1_pixels = np.count_nonzero(mask1)
        mask2_pixels = np.count_nonzero(mask2)

        assert combined_pixels == mask1_pixels + mask2_pixels


class TestSemanticSchemas:
    """Test Pydantic models for semantic data."""

    def test_semantic_element_wall_type(self):
        """SemanticElement correctly identifies wall types."""
        element = SemanticElement(
            id="wall_001",
            type="exterior_wall",
            confidence=0.95,
            geometry={"type": "polygon", "coordinates": [[0, 0], [100, 0], [100, 10], [0, 10]]},
        )
        assert element.is_wall_type
        assert not element.is_opening

    def test_semantic_element_opening_type(self):
        """SemanticElement correctly identifies openings."""
        element = SemanticElement(
            id="window_001",
            type="window",
            confidence=0.85,
            geometry={"type": "rectangle", "x": 50, "y": 0, "width": 40, "height": 10},
        )
        assert not element.is_wall_type
        assert element.is_opening

    def test_semantic_element_get_polygon(self):
        """Extract polygon from geometry."""
        coords = [[0, 0], [100, 0], [100, 10], [0, 10]]
        element = SemanticElement(
            id="test",
            type="interior_wall",
            confidence=0.9,
            geometry={"type": "polygon", "coordinates": coords},
        )
        assert element.get_polygon() == coords

    def test_semantic_element_get_bounding_box(self):
        """Extract bounding box from geometry."""
        element = SemanticElement(
            id="test",
            type="sofa",
            confidence=0.8,
            geometry={"type": "rectangle", "x": 10, "y": 20, "width": 100, "height": 50},
        )
        bb = element.get_bounding_box()
        assert bb is not None
        assert bb.x == 10
        assert bb.y == 20
        assert bb.width == 100
        assert bb.height == 50

    def test_floor_plan_analysis_wall_elements(self):
        """FloorPlanAnalysis filters wall elements."""
        analysis = FloorPlanAnalysis(
            page_dimensions={"width_px": 1000, "height_px": 800},
            elements=[
                SemanticElement(
                    id="wall_1",
                    type="exterior_wall",
                    confidence=0.95,
                    geometry={"type": "polygon", "coordinates": [[0, 0], [10, 0]]},
                ),
                SemanticElement(
                    id="window_1",
                    type="window",
                    confidence=0.85,
                    geometry={"type": "rectangle", "x": 5, "y": 0, "width": 3, "height": 1},
                ),
                SemanticElement(
                    id="wall_2",
                    type="interior_wall",
                    confidence=0.90,
                    geometry={"type": "polygon", "coordinates": [[10, 0], [10, 10]]},
                ),
            ],
        )

        walls = analysis.wall_elements
        assert len(walls) == 2
        assert all(w.is_wall_type for w in walls)

        openings = analysis.opening_elements
        assert len(openings) == 1
        assert openings[0].type == "window"


class TestGeminiPreprocessorMocked:
    """Test Gemini preprocessor with mocked API."""

    @pytest.fixture
    def mock_gemini_response(self):
        """Create a mock Gemini API response."""
        return {
            "floor_plan_analysis": {
                "detected_scale": "1:100",
                "page_dimensions": {"width_px": 1000, "height_px": 800},
                "elements": [
                    {
                        "id": "element_001",
                        "type": "exterior_wall",
                        "confidence": 0.95,
                        "reasoning": "Thick black line on perimeter",
                        "geometry": {
                            "type": "polygon",
                            "coordinates": [[0, 0], [500, 0], [500, 10], [0, 10]],
                        },
                        "properties": {"thickness_px": 10},
                    },
                    {
                        "id": "element_002",
                        "type": "window",
                        "confidence": 0.85,
                        "reasoning": "Opening on exterior wall",
                        "geometry": {
                            "type": "rectangle",
                            "x": 100,
                            "y": 0,
                            "width": 60,
                            "height": 10,
                        },
                    },
                ],
                "rooms": [
                    {
                        "id": "room_001",
                        "type": "LIVING",
                        "boundary_polygon": [[0, 0], [500, 0], [500, 400], [0, 400]],
                    }
                ],
                "processing_notes": ["Test response"],
            }
        }

    def test_parse_response_extracts_elements(self, mock_gemini_response):
        """Parse response correctly extracts elements."""
        from app.services.gemini_preprocessor import GeminiFloorPlanPreprocessor

        # Create preprocessor instance (will fail without API key, but we can test parsing)
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test_key"}):
            with patch("google.generativeai.configure"):
                with patch("google.generativeai.GenerativeModel"):
                    preprocessor = GeminiFloorPlanPreprocessor()

                    # Test the _parse_response method directly
                    response_json = json.dumps(mock_gemini_response)
                    analysis = preprocessor._parse_response(response_json, (800, 1000))

                    assert analysis.detected_scale == "1:100"
                    assert len(analysis.elements) == 2
                    assert analysis.elements[0].type == "exterior_wall"
                    assert analysis.elements[0].confidence == 0.95
                    assert len(analysis.rooms) == 1

    def test_render_semantic_image(self, mock_gemini_response):
        """Render semantic image uses correct colors."""
        from app.services.gemini_preprocessor import GeminiFloorPlanPreprocessor

        with patch.dict("os.environ", {"GEMINI_API_KEY": "test_key"}):
            with patch("google.generativeai.configure"):
                with patch("google.generativeai.GenerativeModel"):
                    preprocessor = GeminiFloorPlanPreprocessor()

                    # Parse the mock response
                    response_json = json.dumps(mock_gemini_response)
                    analysis = preprocessor._parse_response(response_json, (800, 1000))

                    # Create a dummy original image
                    original_image = np.full((800, 1000, 3), 255, dtype=np.uint8)

                    # Render semantic image
                    semantic_image = preprocessor.render_semantic_image(
                        original_image, analysis
                    )

                    assert semantic_image.shape == original_image.shape

                    # Check that wall color is present (pure red in BGR)
                    # exterior_wall is (255, 0, 0) RGB = (0, 0, 255) BGR
                    wall_color_bgr = (0, 0, 255)
                    wall_pixels = np.all(
                        np.abs(semantic_image - wall_color_bgr) <= 15, axis=2
                    )
                    assert np.any(wall_pixels), "Wall color not found in semantic image"


class TestMeshGeneratorSemantic:
    """Test semantic mesh generation."""

    def test_generate_mesh_semantic_from_elements(self):
        """Generate mesh from semantic elements."""
        from app.services.mesh_generator import generate_mesh_semantic

        elements = [
            SemanticElement(
                id="wall_001",
                type="exterior_wall",
                confidence=0.95,
                geometry={
                    "type": "line",
                    "x1": 0,
                    "y1": 0,
                    "x2": 1000,
                    "y2": 0,
                },
            ),
            SemanticElement(
                id="wall_002",
                type="exterior_wall",
                confidence=0.95,
                geometry={
                    "type": "line",
                    "x1": 1000,
                    "y1": 0,
                    "x2": 1000,
                    "y2": 1000,
                },
            ),
        ]

        walls = []  # Empty fallback - using elements

        result = generate_mesh_semantic(
            elements=elements,
            walls=walls,
            wall_height_mm=2400,
            wall_thickness_mm=110,
            scale_value=1.0,
            include_ceiling=True,
            include_floor=True,
        )

        assert result.glb_base64
        assert result.obj_data
        assert result.mtl_data
        assert result.vertex_count > 0
        assert result.face_count > 0

    def test_generate_mesh_semantic_fallback_to_walls(self):
        """Falls back to wall segments when no elements."""
        from app.services.mesh_generator import generate_mesh_semantic

        elements = []  # No elements

        walls = [
            WallSegment(x1=0, y1=0, x2=1000, y2=0, thickness=110),
            WallSegment(x1=1000, y1=0, x2=1000, y2=1000, thickness=110),
        ]

        result = generate_mesh_semantic(
            elements=elements,
            walls=walls,
            wall_height_mm=2400,
            wall_thickness_mm=110,
            scale_value=1.0,
        )

        assert result.vertex_count > 0
        assert result.face_count > 0


class TestPipeline:
    """Test the hybrid pipeline orchestration."""

    def test_pipeline_result_structure(self):
        """PipelineResult has all required fields."""
        from app.services.pipeline import PipelineResult

        result = PipelineResult(
            walls=[],
            raw_lines=[],
            scale=ScaleInfo(confidence=ScaleConfidence.LOW),
            elements=[],
            semantic_image=None,
            analysis=None,
            page_width=1000,
            page_height=800,
            gemini_used=False,
            fallback_used=True,
            processing_time_ms=100,
            notes=["Test note"],
        )

        assert result.page_width == 1000
        assert result.fallback_used
        assert len(result.notes) == 1

    def test_to_semantic_parse_response(self):
        """Convert PipelineResult to SemanticParseResponse."""
        from app.services.pipeline import PipelineResult, to_semantic_parse_response

        result = PipelineResult(
            walls=[WallSegment(x1=0, y1=0, x2=100, y2=0, thickness=10)],
            raw_lines=[],
            scale=ScaleInfo(pixels_per_mm=0.5, confidence=ScaleConfidence.MEDIUM),
            elements=[],
            semantic_image=np.zeros((100, 100, 3), dtype=np.uint8),
            analysis=None,
            page_width=100,
            page_height=100,
            gemini_used=True,
            fallback_used=False,
            processing_time_ms=500,
            notes=[],
        )

        response = to_semantic_parse_response(result)

        assert response.page_width == 100
        assert response.gemini_used
        assert len(response.walls) == 1
        assert response.semantic_image_base64  # Should have base64 data
