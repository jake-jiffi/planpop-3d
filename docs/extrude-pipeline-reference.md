# Extrude Pipeline Workflow Guide
## For Claude Code Collaborators

This document explains the complete workflow of the Extrude pipeline - an automated system that converts 2D architectural floor plans into 3D Blender-ready geometry.

---

## Pipeline Overview

```
Colorized PNG → Python Extraction → geometry.json → Blender Import → 3D Model
```

**Last Successful Test**: Rydalmere floor plan (2208×1952 px)
- 16 walls, 16 doors, 3 windows, 3 counters extracted
- 100% validation pass rate
- <1 second extraction time

---

## Stage 1: Input (Colorized Floor Plan)

The pipeline expects a **Nanobanana-colorized** PNG image with semantic color coding:

| Element | Color | RGB |
|---------|-------|-----|
| Walls | Red | (255, 0, 0) |
| Doors | Blue | (0, 0, 255) |
| Windows | Cyan | (0, 255, 255) |
| Counters | Orange | (255, 128, 0) |
| Scale bar | Magenta | (255, 0, 255) |
| Text | Green | (0, 255, 0) |
| Stairs | Yellow | (255, 255, 0) |

**Input location**: `input example/Input example 1.png`

---

## Stage 2: Geometry Extraction

### Entry Point
```bash
python main.py <image_path> -s <scale> [-d] [-v]
```

**Key flags**:
- `-s 0.01216` - Scale in meters per pixel (required for accuracy)
- `-d` - Generate debug overlay images
- `-v` - Run full validation

### Core Modules

#### [main.py](main.py) - Orchestration
Coordinates the pipeline, calls each extractor, generates JSON output.

#### [scale_solver.py](scale_solver.py) - Scale Detection
- `solve_scale()` - Main function with priority order:
  1. Manual scale input (highest confidence)
  2. Scale bar + OCR detection (fallback)
- Returns `meters_per_pixel` float

#### [geometry_extractors.py](geometry_extractors.py) - Geometry Extraction
Class `GeometryExtractor(meters_per_pixel)` with methods:
- `extract_walls()` - Red channel → wall polygons
- `extract_doors()` - Blue channel → door lines (filters swing arcs via curvature)
- `extract_windows()` - Purple channel → window openings
- `extract_counters()` - Brown channel → counter polygons (with RDP simplification)

**Algorithm pattern**:
```
Color mask extraction
    ↓
Connected components (scipy.ndimage.label)
    ↓
Contour approximation (cv2.approxPolyDP)
    ↓
Area/length filtering
    ↓
Coordinate transform (pixels → meters, Y-flip for Blender)
```

#### [validators.py](validators.py) - Quality Checks
Validates all extracted geometry against sanity rules:
- Scale range: 0.002–0.02 m/px
- Door length: 0.4–1.3m
- Window length: ≥0.3m
- Counter area: ≥0.2 m²
- Wall area: ≥0.5 m²

#### [config.py](config.py) - Configuration
Color thresholds and default assumptions (wall height, door height, etc.)

#### [overlays.py](overlays.py) - Debug Visualization
Generates overlay images showing detected elements for verification.

---

## Stage 3: JSON Output

Output written to `extrude_output/geometry.json`:

```json
{
  "meta": {
    "source_image": "filename.png",
    "meters_per_pixel": 0.01216,
    "scale_method": "manual",
    "scale_confidence": "MANUAL",
    "generation_timestamp": "2026-01-19T..."
  },
  "assumptions": {
    "wall_height_m": 2.7,
    "door_height_m": 2.1,
    "door_thickness_m": 0.0254,
    "window_sill_m": 0.9,
    "window_head_m": 2.1,
    "counter_height_m": 0.9
  },
  "objects": {
    "walls": [...],
    "doors": [...],
    "windows": [...],
    "counters": [...]
  },
  "statistics": {
    "total_walls": 16,
    "total_doors": 16,
    "total_windows": 3,
    "total_counters": 3
  }
}
```

### Object Schemas

**Wall**:
```json
{
  "id": "wall_000",
  "footprint_m": [[x, y], [x, y], ...],
  "holes_m": [],
  "height_m": 2.7
}
```

**Door**:
```json
{
  "id": "door_000",
  "leaf": {
    "endpoint_1_m": [x, y],
    "endpoint_2_m": [x, y],
    "thickness_m": 0.0254
  },
  "opening": {
    "endpoint_1_m": [x, y],
    "endpoint_2_m": [x, y]
  },
  "height_m": 2.1
}
```

**Window**:
```json
{
  "id": "window_000",
  "opening": {
    "endpoint_1_m": [x, y],
    "endpoint_2_m": [x, y]
  },
  "sill_height_m": 0.9,
  "head_height_m": 2.1
}
```

**Counter**:
```json
{
  "id": "counter_000",
  "footprint_m": [[x, y], ...],
  "height_m": 0.9
}
```

---

## Stage 4: Blender Import

### Add-on Location
`blender_importer/` directory contains a Blender add-on.

### Key Files

#### [blender_importer/__init__.py](blender_importer/__init__.py)
Registers Blender operator `EXTRUDE_OT_import_geometry`
- Menu: File → Import → Extrude Floor Plan (.json)
- Options: materials, lighting, camera, ground plane

#### [blender_importer/importer.py](blender_importer/importer.py)
Main import logic (~800 lines). Key functions:

- `import_geometry_json(filepath, create_materials=True)` - Main entry
- `import_walls()` - Creates wall meshes with door headers
- `import_doors()` - Creates door frame geometry
- `import_windows()` - Creates window openings with validation
- `import_counters()` - Creates counter surfaces with RDP simplification

**Recent fixes implemented**:
1. **Door headers** - Bridging geometry above doors (2.1m-2.7m) to eliminate visual gaps
2. **Window validation** - 7-rule validation before geometry creation
3. **Counter simplification** - RDP algorithm reduces vertices 50-75%

#### [blender_importer/materials.py](blender_importer/materials.py)
Material definitions:
- Wall: off-white (0.85, 0.84, 0.82)
- Door: wood brown (0.55, 0.35, 0.15)
- Window: light blue glass (0.9, 0.95, 1.0)
- Counter: granite (0.65, 0.60, 0.55)

### Installation
```bash
cp -r blender_importer ~/.config/blender/4.0/scripts/addons/
# Restart Blender, enable add-on in preferences
```

---

## Running the Complete Workflow

### Step 1: Extract Geometry
```bash
cd "/Users/davidesber/Documents/Claude Coding Projects/Extrude lost"
python main.py "input example/Input example 1.png" -s 0.01216 -d -v
```

**Output files**:
- `extrude_output/geometry.json` - 3D geometry data
- `extrude_output/validation_report.json` - Quality report
- `extrude_output/overlay_*.png` - Debug visualizations

### Step 2: Import to Blender
1. Open Blender
2. File → Import → Extrude Floor Plan (.json)
3. Select `extrude_output/geometry.json`
4. Enable options (materials, lighting, etc.)
5. Click Import

### Step 3: Verify
Check in Blender:
- Walls extend floor to ceiling (0m to 2.7m)
- Door headers bridge gaps above doors
- Windows positioned correctly (sill 0.9m, head 2.1m)
- Counters are smooth (simplified polygons)

---

## File Structure Reference

```
Extrude lost/
├── main.py                    # CLI entry point
├── config.py                  # Configuration
├── scale_solver.py            # Scale detection
├── geometry_extractors.py     # Core extraction
├── validators.py              # Validation
├── overlays.py                # Debug images
│
├── blender_importer/
│   ├── __init__.py            # Blender add-on registration
│   ├── importer.py            # Import logic (walls, doors, windows, counters)
│   ├── materials.py           # Material definitions
│   └── validators.py          # Geometry validation
│
├── input example/
│   └── Input example 1.png    # Test input (Rydalmere plan)
│
├── extrude_output/            # Generated output
│   ├── geometry.json
│   ├── validation_report.json
│   └── overlay_*.png
│
└── Documentation/
    ├── README.md              # User guide
    ├── QUICKSTART.md          # Quick start
    ├── INDEX.md               # Navigation
    └── EXTRACTION_STATUS.md   # Technical details
```

---

## Key Technical Details

### Coordinate System
- **Extraction**: Pixels with Y=0 at top
- **Output JSON**: Meters with Y-flipped for Blender (Y=0 at bottom)
- **Blender**: Z-up, XY plane is floor

### Scale Calibration
The Rydalmere test used `0.01216 m/px` (82.24 px/m). This was manually calibrated by measuring a known dimension in the plan.

### Color Detection
Uses RGB Euclidean distance with tolerances:
- Red (walls): tolerance 60
- Blue (doors): tolerance 80
- Purple (windows): tolerance 80
- Brown (counters): tolerance 60

### Door Detection Algorithm
1. Extract blue channel
2. Find connected components
3. Use PCA to fit lines to each component
4. Filter swing arcs by detecting curvature (curved = arc, straight = door leaf)
5. Keep only line segments 0.4m-1.3m (standard door width)

### Counter Simplification (RDP)
Ramer-Douglas-Peucker algorithm with epsilon=0.02m (2cm):
- Removes micro-variations from noisy contours
- Preserves overall shape
- Reduces vertices 50-75% (e.g., 47 → 12 vertices)

---

## Test Results Summary

**Rydalmere Floor Plan**:
- Input: 2208×1952 px colorized PNG
- Scale: 0.01216 m/px
- Extraction time: <1 second

| Element | Detected | Validated |
|---------|----------|-----------|
| Walls | 16 | ✓ 100% |
| Doors | 16 | ✓ 100% |
| Windows | 3 | ✓ 100% |
| Counters | 3 | ✓ 100% |

**Geometry fixes verified**:
- ✓ All 16 doors have header geometry
- ✓ All 3 windows pass 7-rule validation
- ✓ All 3 counters simplified and closed

---

## Known Limitations

1. **Window detection**: Only obvious openings detected (purple regions)
2. **OCR scale detection**: Unreliable; use manual scale
3. **Single floor only**: Multi-story not supported
4. **PNG only**: No PDF support yet

---

## Extending the Pipeline

### Adding New Element Types
1. Add color constant to `config.py`
2. Add extraction method to `GeometryExtractor` class
3. Add validation rules to `validators.py`
4. Add import function to `blender_importer/importer.py`
5. Update JSON schema in `main.py`

### Improving Detection
- Adjust color tolerances in `geometry_extractors.py`
- Modify area/length thresholds for filtering
- Add morphological operations for edge cases

---

## Quick Reference Commands

```bash
# Basic extraction
python main.py image.png -s 0.01216

# With debug overlays
python main.py image.png -s 0.01216 -d

# Full validation
python main.py image.png -s 0.01216 -d -v

# Custom output directory
python main.py image.png -s 0.01216 --output-dir ./results
```

---

**Last updated**: 2026-02-05
**Pipeline status**: Production-ready (proof of concept complete)
