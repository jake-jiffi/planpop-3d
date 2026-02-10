"""Pydantic models for semantic floor plan processing."""

from __future__ import annotations

from enum import Enum
from typing import Optional, Union, Literal

from pydantic import BaseModel, Field

from app.models.schemas import WallSegment, ScaleInfo, LineSegment


class ElementType(str, Enum):
    """All supported architectural element types."""

    # Structural elements (Red family)
    EXTERIOR_WALL = "exterior_wall"
    INTERIOR_WALL = "interior_wall"
    LOAD_BEARING_WALL = "load_bearing_wall"

    # Openings (Blue family)
    WINDOW = "window"
    SLIDING_DOOR = "sliding_door"
    HINGED_DOOR = "hinged_door"
    BI_FOLD_DOOR = "bi_fold_door"
    POCKET_DOOR = "pocket_door"
    GARAGE_DOOR = "garage_door"
    DOOR_SWING_ARC = "door_swing_arc"

    # Bathroom elements (Cyan/Teal family)
    SHOWER_SCREEN = "shower_screen"
    BATH_GLASS = "bath_glass"
    TOILET = "toilet"
    BATHTUB = "bathtub"
    SINK_BATHROOM = "sink_bathroom"
    SHOWER_BASE = "shower_base"

    # Kitchen elements (Orange family)
    KITCHEN_COUNTER = "kitchen_counter"
    KITCHEN_ISLAND = "kitchen_island"
    SINK_KITCHEN = "sink_kitchen"
    STOVE_COOKTOP = "stove_cooktop"
    REFRIGERATOR = "refrigerator"
    DISHWASHER = "dishwasher"
    OVEN = "oven"

    # Furniture - Bedroom (Brown family)
    BED_SINGLE = "bed_single"
    BED_DOUBLE = "bed_double"
    BED_QUEEN = "bed_queen"
    BED_KING = "bed_king"
    WARDROBE = "wardrobe"
    BEDSIDE_TABLE = "bedside_table"
    DRESSER = "dresser"

    # Furniture - Living (Green family)
    SOFA = "sofa"
    SOFA_SECTIONAL = "sofa_sectional"
    ARMCHAIR = "armchair"
    COFFEE_TABLE = "coffee_table"
    TV_UNIT = "tv_unit"
    BOOKSHELF = "bookshelf"
    DINING_TABLE = "dining_table"
    DINING_CHAIR = "dining_chair"

    # Laundry (Purple family)
    WASHING_MACHINE = "washing_machine"
    DRYER = "dryer"
    LAUNDRY_TUB = "laundry_tub"
    LAUNDRY_BENCH = "laundry_bench"

    # Utilities
    STAIRS = "stairs"
    FIREPLACE = "fireplace"
    BALCONY_RAILING = "balcony_railing"
    DECK = "deck"


class RoomType(str, Enum):
    """Room type classifications."""

    LIVING = "room_living"
    BEDROOM = "room_bedroom"
    BATHROOM = "room_bathroom"
    KITCHEN = "room_kitchen"
    GARAGE = "room_garage"
    OUTDOOR = "room_outdoor"
    HALLWAY = "hallway"
    LAUNDRY = "laundry"
    DINING = "dining"
    STUDY = "study"
    UNKNOWN = "unknown"


class BoundingBox(BaseModel):
    """Axis-aligned bounding box."""

    x: float = Field(description="Top-left X coordinate")
    y: float = Field(description="Top-left Y coordinate")
    width: float = Field(description="Width of the bounding box")
    height: float = Field(description="Height of the bounding box")


class LineGeometry(BaseModel):
    """Line geometry with start and end points."""

    x1: float
    y1: float
    x2: float
    y2: float


class ElementProperties(BaseModel):
    """Additional properties for a semantic element."""

    thickness_px: Optional[float] = Field(
        default=None, description="Thickness in pixels (for walls)"
    )
    width_m: Optional[float] = Field(
        default=None, description="Estimated real-world width in meters"
    )
    height_m: Optional[float] = Field(
        default=None, description="Estimated real-world height in meters"
    )
    opens_to: Optional[str] = Field(
        default=None, description="Room name or 'outdoor' (for doors/windows)"
    )
    swing_direction: Optional[Literal["left", "right", "none"]] = Field(
        default=None, description="Door swing direction"
    )


class SemanticElement(BaseModel):
    """A detected semantic element in the floor plan."""

    id: str = Field(description="Unique identifier for this element")
    type: str = Field(description="Element type (e.g., 'exterior_wall', 'window')")
    confidence: float = Field(ge=0.0, le=1.0, description="Detection confidence")
    reasoning: Optional[str] = Field(
        default=None, description="Brief explanation of classification"
    )
    geometry: dict = Field(
        description="Geometry definition with 'type' and coordinates"
    )
    properties: Optional[ElementProperties] = None

    @property
    def is_wall_type(self) -> bool:
        """Check if this element is a structural wall."""
        return self.type in {
            ElementType.EXTERIOR_WALL.value,
            ElementType.INTERIOR_WALL.value,
            ElementType.LOAD_BEARING_WALL.value,
        }

    @property
    def is_opening(self) -> bool:
        """Check if this element is a door or window."""
        return self.type in {
            ElementType.WINDOW.value,
            ElementType.SLIDING_DOOR.value,
            ElementType.HINGED_DOOR.value,
            ElementType.BI_FOLD_DOOR.value,
            ElementType.POCKET_DOOR.value,
            ElementType.GARAGE_DOOR.value,
        }

    def get_polygon(self) -> Optional[list[list[float]]]:
        """Extract polygon coordinates if geometry is polygon type."""
        if self.geometry.get("type") == "polygon":
            return self.geometry.get("coordinates")
        return None

    def get_bounding_box(self) -> Optional[BoundingBox]:
        """Extract bounding box if geometry is rectangle type."""
        if self.geometry.get("type") == "rectangle":
            return BoundingBox(
                x=self.geometry.get("x", 0),
                y=self.geometry.get("y", 0),
                width=self.geometry.get("width", 0),
                height=self.geometry.get("height", 0),
            )
        return None

    def get_line(self) -> Optional[LineGeometry]:
        """Extract line geometry if geometry is line type."""
        if self.geometry.get("type") == "line":
            return LineGeometry(
                x1=self.geometry.get("x1", 0),
                y1=self.geometry.get("y1", 0),
                x2=self.geometry.get("x2", 0),
                y2=self.geometry.get("y2", 0),
            )
        return None


class RoomDimensions(BaseModel):
    """Room dimensions in meters."""

    width: Optional[float] = Field(default=None, description="Room width in meters")
    length: Optional[float] = Field(default=None, description="Room length in meters")


class RoomInfo(BaseModel):
    """Detected room information."""

    id: str = Field(description="Unique identifier for this room")
    type: RoomType = Field(description="Room type classification")
    boundary_polygon: list[list[float]] = Field(
        description="Room boundary as [[x1, y1], [x2, y2], ...]"
    )
    area_sqm: Optional[float] = Field(
        default=None, description="Estimated room area in square meters"
    )
    dimensions_m: Optional[RoomDimensions] = Field(
        default=None, description="Room dimensions in meters"
    )
    name: Optional[str] = Field(
        default=None, description="Room name if labeled on plan"
    )


class ReferenceMeasurement(BaseModel):
    """A single measurement found on the floor plan."""

    label: Optional[str] = Field(default=None, description="What was measured (e.g., 'Living room width')")
    value_text: Optional[str] = Field(default=None, description="Original text (e.g., '3.5m')")
    value_meters: Optional[float] = Field(default=None, description="Value converted to meters")
    pixel_distance: Optional[float] = Field(default=None, description="Distance in pixels on the image")


class InferredDimensions(BaseModel):
    """Overall building dimensions inferred from scale."""

    total_width_m: Optional[float] = Field(default=None, description="Total building width in meters")
    total_height_m: Optional[float] = Field(default=None, description="Total building depth in meters")
    total_area_sqm: Optional[float] = Field(default=None, description="Total floor area in square meters")


class ScaleDetection(BaseModel):
    """Scale information detected from the floor plan by Gemini."""

    detected_scale: Optional[str] = Field(
        default=None, description="Detected scale string (e.g., '1:100')"
    )
    pixels_per_meter: Optional[float] = Field(
        default=None, description="Calculated pixels per meter"
    )
    confidence: Optional[str] = Field(
        default="low", description="Confidence level: high, medium, low"
    )
    measurement_source: Optional[str] = Field(
        default=None, description="Description of how scale was determined"
    )
    unit_system: Optional[str] = Field(
        default="metric", description="Unit system detected: metric or imperial"
    )
    reference_measurements: list[ReferenceMeasurement] = Field(
        default_factory=list, description="Measurements found on the plan"
    )
    inferred_dimensions: Optional[InferredDimensions] = Field(
        default=None, description="Overall building dimensions"
    )


class FloorPlanAnalysis(BaseModel):
    """Complete semantic analysis of a floor plan from Gemini."""

    scale_detection: Optional[ScaleDetection] = Field(
        default=None, description="Scale detection results from Gemini"
    )
    detected_scale: Optional[str] = Field(
        default=None, description="Detected scale (e.g., '1:100') - legacy field"
    )
    page_dimensions: dict = Field(
        description="Page dimensions with 'width_px' and 'height_px'"
    )
    elements: list[SemanticElement] = Field(
        default_factory=list, description="All detected elements"
    )
    rooms: list[RoomInfo] = Field(
        default_factory=list, description="Detected rooms"
    )
    processing_notes: list[str] = Field(
        default_factory=list, description="Any ambiguities or assumptions made"
    )

    @property
    def pixels_per_meter(self) -> float:
        """Get pixels per meter from scale detection, or default."""
        if self.scale_detection and self.scale_detection.pixels_per_meter:
            return self.scale_detection.pixels_per_meter
        # Default: assume 1:100 scale at ~96 DPI = ~10 pixels per meter
        return 10.0

    @property
    def scale_confidence(self) -> str:
        """Get scale detection confidence."""
        if self.scale_detection and self.scale_detection.confidence:
            return self.scale_detection.confidence
        return "low"

    @property
    def wall_elements(self) -> list[SemanticElement]:
        """Get all structural wall elements."""
        return [e for e in self.elements if e.is_wall_type]

    @property
    def opening_elements(self) -> list[SemanticElement]:
        """Get all door and window elements."""
        return [e for e in self.elements if e.is_opening]

    @property
    def image_width(self) -> int:
        """Get image width in pixels."""
        return self.page_dimensions.get("width_px", 0)

    @property
    def image_height(self) -> int:
        """Get image height in pixels."""
        return self.page_dimensions.get("height_px", 0)


class SemanticParseResponse(BaseModel):
    """Response from the /parse/semantic endpoint."""

    # Page dimensions
    page_width: float = Field(description="Width in pixels")
    page_height: float = Field(description="Height in pixels")

    # Semantic analysis from Gemini
    elements: list[SemanticElement] = Field(
        default_factory=list, description="Detected semantic elements"
    )
    rooms: list[RoomInfo] = Field(
        default_factory=list, description="Detected rooms"
    )

    # Semantic image (color-coded by Gemini)
    semantic_image_base64: str = Field(
        description="Color-coded semantic image as base64 PNG"
    )

    # Original floor plan image (for display in 3D model)
    original_image_base64: str = Field(
        default="", description="Original floor plan image as base64 PNG"
    )

    # Backward-compatible wall segments (from hybrid pipeline)
    walls: list[WallSegment] = Field(
        default_factory=list, description="Wall segments for /generate endpoint"
    )
    raw_lines: list[LineSegment] = Field(
        default_factory=list, description="Raw extracted lines"
    )

    # Scale info
    scale: ScaleInfo = Field(description="Scale detection results")

    # Wall contours for solid 3D extrusion (from semantic image)
    wall_contours: list[dict] = Field(
        default_factory=list,
        description="Wall contours for solid 3D extrusion. Each dict has: "
                    "'points' (list of [x,y] tuples), 'is_outer' (bool), "
                    "'children' (list of child contour indices for holes)"
    )

    # Processing metadata
    gemini_used: bool = Field(
        default=True, description="Whether Gemini was used for analysis"
    )
    fallback_used: bool = Field(
        default=False, description="Whether CubiCasa5K fallback was used"
    )
    processing_time_ms: int = Field(
        default=0, description="Total processing time in milliseconds"
    )
    processing_notes: list[str] = Field(
        default_factory=list, description="Processing notes and warnings"
    )


class SemanticGenerateRequest(BaseModel):
    """Request for semantic-aware 3D mesh generation."""

    # Semantic elements (primary input)
    elements: list[SemanticElement] = Field(
        default_factory=list,
        description="Semantic elements from Gemini analysis",
    )

    # Backward-compatible wall segments (fallback)
    walls: list[WallSegment] = Field(
        default_factory=list,
        description="Wall segments (used if elements is empty)",
    )

    # Generation parameters
    wall_height_mm: float = Field(
        default=2400.0, description="Default wall height in millimeters"
    )
    wall_thickness_mm: float = Field(
        default=110.0, description="Default wall thickness in millimeters"
    )
    scale_value: float = Field(
        default=1.0,
        description="Millimeters per coordinate unit",
    )
    include_ceiling: bool = Field(default=True)
    include_floor: bool = Field(default=True)
    include_furniture: bool = Field(
        default=False, description="Whether to include furniture geometry"
    )
    include_fixtures: bool = Field(
        default=False, description="Whether to include bathroom/kitchen fixtures"
    )


class SemanticGenerateResponse(BaseModel):
    """Response from semantic-aware 3D generation."""

    glb_base64: str = Field(description="Base64-encoded GLB binary data")
    obj_data: str = Field(description="OBJ file content as text")
    mtl_data: str = Field(description="MTL file content as text")
    vertex_count: int
    face_count: int

    # Additional metadata
    element_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Count of each element type in the generated mesh",
    )
    total_floor_area_sqm: Optional[float] = Field(
        default=None, description="Total floor area in square meters"
    )
