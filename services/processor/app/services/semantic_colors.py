"""
Semantic color palette for floor plan element classification.

This color palette uses PURE RGB values for reliable detection.
The simplified palette makes extraction more robust.
Use ±15 tolerance when extracting colors to handle compression artifacts.
"""

from typing import Dict, List, Optional, Tuple

# =============================================================================
# PRIMARY COLOR CONSTANTS - Pure RGB for reliable detection
# These are the colors Gemini is instructed to use in preprocessed images
# =============================================================================
PRIMARY_WALL_COLOR = (255, 0, 0)       # Pure Red - all walls
PRIMARY_DOOR_COLOR = (0, 0, 255)       # Pure Blue - all doors
PRIMARY_WINDOW_COLOR = (0, 255, 255)   # Cyan - windows
PRIMARY_COUNTER_COLOR = (255, 128, 0)  # Orange - counters
PRIMARY_TEXT_COLOR = (0, 255, 0)       # Green - text annotations
PRIMARY_STAIRS_COLOR = (255, 255, 0)   # Yellow - stairs
PRIMARY_SCALE_COLOR = (255, 0, 255)    # Magenta - scale bars

# RGB tuples for each architectural element type
SEMANTIC_COLOR_PALETTE: Dict[str, Tuple[int, int, int]] = {
    # STRUCTURAL ELEMENTS - All walls use PURE RED for reliable detection
    "wall": (255, 0, 0),                  # Pure Red - #FF0000 (generic alias)
    "exterior_wall": (255, 0, 0),         # Pure Red - #FF0000
    "interior_wall": (255, 0, 0),         # Pure Red - #FF0000
    "load_bearing_wall": (255, 0, 0),     # Pure Red - #FF0000

    # OPENINGS - Doors use PURE BLUE, Windows use CYAN
    "window": (0, 255, 255),              # Cyan - #00FFFF
    "door": (0, 0, 255),                  # Pure Blue - #0000FF (generic alias)
    "sliding_door": (0, 0, 255),          # Pure Blue - #0000FF
    "hinged_door": (0, 0, 255),           # Pure Blue - #0000FF
    "bi_fold_door": (0, 0, 255),          # Pure Blue - #0000FF
    "pocket_door": (0, 0, 255),           # Pure Blue - #0000FF
    "garage_door": (0, 0, 255),           # Pure Blue - #0000FF
    "door_swing_arc": (0, 0, 255),        # Pure Blue - #0000FF (same as doors)

    # BATHROOM ELEMENTS (Cyan/Teal Family)
    "shower_screen": (0, 206, 209),       # Dark Turquoise - #00CED1
    "bath_glass": (64, 224, 208),         # Turquoise - #40E0D0
    "toilet": (127, 255, 212),            # Aquamarine - #7FFFD4
    "bathtub": (72, 209, 204),            # Medium Turquoise - #48D1CC
    "sink_bathroom": (32, 178, 170),      # Light Sea Green - #20B2AA
    "shower_base": (95, 158, 160),        # Cadet Blue - #5F9EA0

    # KITCHEN ELEMENTS (Orange)
    "kitchen_counter": (255, 128, 0),     # Orange - #FF8000
    "kitchen_island": (255, 128, 0),      # Orange - #FF8000
    "sink_kitchen": (255, 127, 80),       # Coral - #FF7F50
    "stove_cooktop": (255, 99, 71),       # Tomato - #FF6347
    "refrigerator": (255, 69, 0),         # Orange Red - #FF4500
    "dishwasher": (255, 160, 122),        # Light Salmon - #FFA07A
    "oven": (250, 128, 114),              # Salmon - #FA8072

    # FURNITURE - BEDROOM (Brown Family)
    "bed_single": (139, 69, 19),          # Saddle Brown - #8B4513
    "bed_double": (160, 82, 45),          # Sienna - #A0522D
    "bed_queen": (205, 133, 63),          # Peru - #CD853F
    "bed_king": (210, 105, 30),           # Chocolate - #D2691E
    "wardrobe": (139, 90, 43),            # Dark Goldenrod variant
    "bedside_table": (222, 184, 135),     # Burlywood - #DEB887
    "dresser": (188, 143, 143),           # Rosy Brown - #BC8F8F

    # FURNITURE - LIVING (Green Family)
    "sofa": (34, 139, 34),                # Forest Green - #228B22
    "sofa_sectional": (46, 139, 87),      # Sea Green - #2E8B57
    "armchair": (60, 179, 113),           # Medium Sea Green - #3CB371
    "coffee_table": (143, 188, 143),      # Dark Sea Green - #8FBC8F
    "tv_unit": (85, 107, 47),             # Dark Olive Green - #556B2F
    "bookshelf": (107, 142, 35),          # Olive Drab - #6B8E23
    "dining_table": (128, 128, 0),        # Olive - #808000
    "dining_chair": (154, 205, 50),       # Yellow Green - #9ACD32

    # LAUNDRY (Purple Family)
    "washing_machine": (148, 0, 211),     # Dark Violet - #9400D3
    "dryer": (138, 43, 226),              # Blue Violet - #8A2BE2
    "laundry_tub": (153, 50, 204),        # Dark Orchid - #9932CC
    "laundry_bench": (186, 85, 211),      # Medium Orchid - #BA55D3

    # UTILITIES & FIXTURES
    "stairs": (255, 255, 0),              # Yellow - #FFFF00
    "fireplace": (255, 215, 0),           # Gold - #FFD700
    "balcony_railing": (192, 192, 192),   # Silver - #C0C0C0
    "deck": (244, 164, 96),               # Sandy Brown - #F4A460
    "scale_bar": (255, 0, 255),           # Magenta - same as windows

    # ROOMS (for fill/context - not used in extrusion)
    "room_living": (245, 255, 250),       # Mint Cream (very light)
    "room_bedroom": (255, 250, 240),      # Floral White
    "room_bathroom": (240, 255, 255),     # Azure
    "room_kitchen": (255, 250, 205),      # Lemon Chiffon
    "room_garage": (220, 220, 220),       # Gainsboro
    "room_outdoor": (240, 255, 240),      # Honeydew

    # TEXT/ANNOTATIONS - Green (preserved, not colored over)
    "text_annotation": (0, 255, 0),       # Pure Green - #00FF00 (preserved)
    "dimension_line": (0, 255, 0),        # Pure Green - #00FF00 (preserved)

    # BACKGROUND
    "background": (255, 255, 255),        # White - #FFFFFF
}

# Reverse lookup: RGB tuple -> element name
RGB_TO_ELEMENT: Dict[Tuple[int, int, int], str] = {
    v: k for k, v in SEMANTIC_COLOR_PALETTE.items()
}

# Element categories for processing logic
STRUCTURAL_ELEMENTS: List[str] = [
    "wall",           # Generic wall alias
    "exterior_wall",
    "interior_wall",
    "load_bearing_wall",
]

OPENING_ELEMENTS: List[str] = [
    "window",
    "door",           # Generic door alias
    "sliding_door",
    "hinged_door",
    "bi_fold_door",
    "pocket_door",
    "garage_door",
]

GLASS_ELEMENTS: List[str] = [
    "window",
    "sliding_door",
    "shower_screen",
    "bath_glass",
]

DOOR_ELEMENTS: List[str] = [
    "door",           # Generic door alias
    "sliding_door",
    "hinged_door",
    "bi_fold_door",
    "pocket_door",
    "garage_door",
]

BATHROOM_ELEMENTS: List[str] = [
    "shower_screen",
    "bath_glass",
    "toilet",
    "bathtub",
    "sink_bathroom",
    "shower_base",
]

KITCHEN_ELEMENTS: List[str] = [
    "kitchen_counter",
    "kitchen_island",
    "sink_kitchen",
    "stove_cooktop",
    "refrigerator",
    "dishwasher",
    "oven",
]

FURNITURE_ELEMENTS: List[str] = [
    k for k in SEMANTIC_COLOR_PALETTE
    if k.startswith((
        "bed_",
        "sofa",
        "armchair",
        "coffee_table",
        "dining_",
        "wardrobe",
        "dresser",
        "tv_unit",
        "bookshelf",
        "bedside_table",
    ))
]

LAUNDRY_ELEMENTS: List[str] = [
    "washing_machine",
    "dryer",
    "laundry_tub",
    "laundry_bench",
]

ROOM_ELEMENTS: List[str] = [
    k for k in SEMANTIC_COLOR_PALETTE if k.startswith("room_")
]

# Extrusion heights (mm) for 3D model generation
ELEMENT_HEIGHTS: Dict[str, int] = {
    # Structural
    "wall": 2400,                 # Generic wall (default height)
    "exterior_wall": 2700,
    "interior_wall": 2400,
    "load_bearing_wall": 2700,

    # Openings
    "window": 1200,               # Window height (sill to head)
    "door": 2040,                 # Generic door (default height)
    "sliding_door": 2100,
    "hinged_door": 2040,
    "bi_fold_door": 2100,
    "pocket_door": 2040,
    "garage_door": 2400,

    # Bathroom
    "shower_screen": 2000,
    "bath_glass": 1800,
    "toilet": 400,
    "bathtub": 550,
    "sink_bathroom": 850,
    "shower_base": 50,

    # Kitchen
    "kitchen_counter": 900,
    "kitchen_island": 900,
    "sink_kitchen": 200,          # Sink depth
    "stove_cooktop": 50,          # Cooktop height above counter
    "refrigerator": 1800,
    "dishwasher": 850,
    "oven": 600,

    # Bedroom furniture
    "bed_single": 500,
    "bed_double": 500,
    "bed_queen": 500,
    "bed_king": 500,
    "wardrobe": 2100,
    "bedside_table": 600,
    "dresser": 800,

    # Living furniture
    "sofa": 850,
    "sofa_sectional": 850,
    "armchair": 850,
    "coffee_table": 450,
    "tv_unit": 500,
    "bookshelf": 1800,
    "dining_table": 750,
    "dining_chair": 900,

    # Laundry
    "washing_machine": 850,
    "dryer": 850,
    "laundry_tub": 900,
    "laundry_bench": 900,

    # Utilities
    "stairs": 200,                # per step
    "fireplace": 1200,
    "balcony_railing": 1000,
    "deck": 100,
}

# Window sill heights (mm from floor) - elements that don't start at floor level
ELEMENT_BASE_HEIGHTS: Dict[str, int] = {
    "window": 900,                # Standard window sill height
    "door": 0,                    # Floor level (generic door)
    "sliding_door": 0,            # Floor level
    "hinged_door": 0,
    "bi_fold_door": 0,
    "pocket_door": 0,
    "garage_door": 0,
    "shower_screen": 0,
    "bath_glass": 0,
    "sink_bathroom": 800,         # Vanity height
    "sink_kitchen": 900,          # Counter height
    "stove_cooktop": 900,         # Counter height
    "kitchen_counter": 0,         # Starts at floor (but only 900mm tall)
    "kitchen_island": 0,
}

# Default base height for elements not in the dict
DEFAULT_BASE_HEIGHT: int = 0


def get_element_by_color(
    rgb: Tuple[int, int, int],
    tolerance: int = 5
) -> Optional[str]:
    """
    Look up element type by RGB value with tolerance for compression artifacts.

    Args:
        rgb: RGB tuple to look up
        tolerance: Maximum difference per channel (default ±5)

    Returns:
        Element type string if found, None otherwise
    """
    # First try exact match
    if rgb in RGB_TO_ELEMENT:
        return RGB_TO_ELEMENT[rgb]

    # Try with tolerance
    for color, element in RGB_TO_ELEMENT.items():
        if all(abs(rgb[i] - color[i]) <= tolerance for i in range(3)):
            return element

    return None


def get_color_for_element(element_type: str) -> Optional[Tuple[int, int, int]]:
    """
    Get the RGB color for an element type.

    Args:
        element_type: Element type string (e.g., "exterior_wall")

    Returns:
        RGB tuple if found, None otherwise
    """
    return SEMANTIC_COLOR_PALETTE.get(element_type)


def get_height_for_element(element_type: str, default: int = 2400) -> int:
    """
    Get the extrusion height for an element type.

    Args:
        element_type: Element type string
        default: Default height if element not found (default 2400mm)

    Returns:
        Height in millimeters
    """
    return ELEMENT_HEIGHTS.get(element_type, default)


def get_base_height_for_element(element_type: str) -> int:
    """
    Get the base height (sill height) for an element type.

    Args:
        element_type: Element type string

    Returns:
        Base height in millimeters (0 if element starts at floor)
    """
    return ELEMENT_BASE_HEIGHTS.get(element_type, DEFAULT_BASE_HEIGHT)


def is_structural_element(element_type: str) -> bool:
    """Check if element is a structural wall type."""
    return element_type in STRUCTURAL_ELEMENTS


def is_opening_element(element_type: str) -> bool:
    """Check if element is an opening (door or window)."""
    return element_type in OPENING_ELEMENTS


def is_glass_element(element_type: str) -> bool:
    """Check if element should be rendered as glass."""
    return element_type in GLASS_ELEMENTS


def is_furniture_element(element_type: str) -> bool:
    """Check if element is furniture."""
    return element_type in FURNITURE_ELEMENTS
