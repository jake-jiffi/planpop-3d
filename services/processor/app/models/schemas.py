"""Pydantic models for the PlanPop 3D processor API."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class FileType(str, Enum):
    """Detected floor plan file type."""

    VECTOR_PDF = "vector_pdf"
    RASTER_PDF = "raster_pdf"
    IMAGE = "image"


class ScaleConfidence(str, Enum):
    """Confidence level for detected scale."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class LineSegment(BaseModel):
    """A raw line segment extracted from a floor plan."""

    x1: float
    y1: float
    x2: float
    y2: float


class WallSegment(BaseModel):
    """A detected wall defined by its centerline and thickness."""

    x1: float = Field(description="Start X coordinate of wall centerline")
    y1: float = Field(description="Start Y coordinate of wall centerline")
    x2: float = Field(description="End X coordinate of wall centerline")
    y2: float = Field(description="End Y coordinate of wall centerline")
    thickness: float = Field(
        default=110.0, description="Wall thickness in the same units as coordinates"
    )


class WallBoundary(BaseModel):
    """A wall defined by its two boundary edges (exact geometry, no guessing).

    The wall footprint is a quadrilateral formed by the 4 corner points.
    Edge 1: (e1_x1, e1_y1) -> (e1_x2, e1_y2)
    Edge 2: (e2_x1, e2_y1) -> (e2_x2, e2_y2)

    The edges should be parallel and represent opposite sides of the wall.
    """

    # Edge 1 (one side of the wall)
    e1_x1: float = Field(description="Edge 1 start X")
    e1_y1: float = Field(description="Edge 1 start Y")
    e1_x2: float = Field(description="Edge 1 end X")
    e1_y2: float = Field(description="Edge 1 end Y")

    # Edge 2 (opposite side of the wall)
    e2_x1: float = Field(description="Edge 2 start X")
    e2_y1: float = Field(description="Edge 2 start Y")
    e2_x2: float = Field(description="Edge 2 end X")
    e2_y2: float = Field(description="Edge 2 end Y")

    def get_corners(self) -> list[tuple[float, float]]:
        """Get the 4 corners of the wall footprint in order (for polygon extrusion)."""
        # Order: edge1_start -> edge1_end -> edge2_end -> edge2_start
        # This creates a proper quad winding
        return [
            (self.e1_x1, self.e1_y1),
            (self.e1_x2, self.e1_y2),
            (self.e2_x2, self.e2_y2),
            (self.e2_x1, self.e2_y1),
        ]

    @property
    def thickness(self) -> float:
        """Calculate the actual wall thickness from edge separation."""
        import math
        # Perpendicular distance between the two parallel edges
        # Use midpoint of edge1 and calculate distance to edge2 line
        mid1_x = (self.e1_x1 + self.e1_x2) / 2
        mid1_y = (self.e1_y1 + self.e1_y2) / 2
        mid2_x = (self.e2_x1 + self.e2_x2) / 2
        mid2_y = (self.e2_y1 + self.e2_y2) / 2
        return math.hypot(mid2_x - mid1_x, mid2_y - mid1_y)


class ScaleInfo(BaseModel):
    """Detected or provided scale information."""

    pixels_per_mm: Optional[float] = Field(
        default=None, description="Detected pixels (or PDF units) per millimetre"
    )
    confidence: ScaleConfidence = Field(default=ScaleConfidence.LOW)
    detected_reference: Optional[str] = Field(
        default=None,
        description="Description of the reference used for scale detection",
    )


class ParseResponse(BaseModel):
    """Response from the /parse endpoint."""

    file_type: FileType
    walls: list[WallSegment]
    raw_lines: list[LineSegment]
    scale: ScaleInfo
    page_width: float = Field(description="Width of the parsed page/image in pixels or PDF units")
    page_height: float = Field(description="Height of the parsed page/image in pixels or PDF units")


class GenerateRequest(BaseModel):
    """Request body for the /generate endpoint."""

    walls: list[WallSegment] = Field(description="Wall segments to generate 3D from")
    wall_height_mm: float = Field(default=2400.0, description="Wall height in millimetres")
    wall_thickness_mm: float = Field(
        default=110.0,
        description="Default wall thickness in millimetres (used if wall segment has no thickness)",
    )
    scale_value: float = Field(
        default=1.0,
        description="Millimetres per coordinate unit. Multiply coordinates by this to get mm.",
    )
    include_ceiling: bool = Field(default=True, description="Whether to include a ceiling mesh")
    include_floor: bool = Field(default=True, description="Whether to include a floor mesh")


class GenerateResponse(BaseModel):
    """Response from the /generate endpoint."""

    glb_base64: str = Field(description="Base64-encoded GLB binary data")
    obj_data: str = Field(description="OBJ file content as text")
    mtl_data: str = Field(description="MTL file content as text")
    vertex_count: int
    face_count: int


class HealthResponse(BaseModel):
    """Response from the /health endpoint."""

    status: str = "ok"
