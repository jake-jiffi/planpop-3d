"""3D mesh generation from wall segments using trimesh.

Creates a white-card model with walls, floor, and optional ceiling,
then exports to GLB and OBJ+MTL formats.
"""

from __future__ import annotations

import base64
import io
import logging
import math
from typing import Optional

import numpy as np
import trimesh

from app.models.schemas import GenerateResponse, WallSegment

logger = logging.getLogger(__name__)

# White material for the card model
WHITE_COLOR = [255, 255, 255, 255]
FLOOR_COLOR = [235, 235, 235, 255]


def generate_mesh(
    walls: list[WallSegment],
    wall_height_mm: float = 2400.0,
    wall_thickness_mm: float = 110.0,
    scale_value: float = 1.0,
    include_ceiling: bool = True,
    include_floor: bool = True,
) -> GenerateResponse:
    """Generate a 3D white-card model from wall segments.

    Each wall segment is defined by a centerline (x1,y1)-(x2,y2) and a thickness.
    Coordinates are multiplied by scale_value to get millimetres, then divided
    by 1000 to produce a model in metres.

    Exports each element as an independent layer:
    - "wall_0", "wall_1", etc. for each wall
    - "floor" for the floor plane
    - "ceiling" for the ceiling plane

    Args:
        walls: Wall centerline segments.
        wall_height_mm: Floor-to-ceiling height in millimetres.
        wall_thickness_mm: Default wall thickness in mm (used when segment has no thickness).
        scale_value: Millimetres per coordinate unit.
        include_ceiling: Whether to generate a ceiling plane.
        include_floor: Whether to generate a floor plane.

    Returns:
        GenerateResponse with base64-encoded GLB and OBJ+MTL text data.
    """
    # Convert wall height to metres
    height_m = wall_height_mm / 1000.0

    # Build geometry dict - each element is an independent layer
    geometries: dict[str, trimesh.Trimesh] = {}
    total_vertices = 0
    total_faces = 0

    # Create each wall as a separate layer
    wall_index = 0
    for wall in walls:
        wall_mesh = _create_wall_mesh(wall, height_m, wall_thickness_mm, scale_value)
        if wall_mesh is not None:
            wall_mesh.visual = trimesh.visual.ColorVisuals(
                mesh=wall_mesh,
                face_colors=np.tile(WHITE_COLOR, (len(wall_mesh.faces), 1)),
            )
            geometries[f"wall_{wall_index}"] = wall_mesh
            total_vertices += len(wall_mesh.vertices)
            total_faces += len(wall_mesh.faces)
            wall_index += 1

    # Collect all wall corner points for floor/ceiling generation (includes thickness)
    floor_points = _collect_floor_points(walls, scale_value, wall_thickness_mm)

    # Floor as its own layer
    if include_floor and len(floor_points) >= 3:
        floor_mesh = _create_horizontal_plane(floor_points, y=0.0, color=FLOOR_COLOR)
        if floor_mesh is not None:
            geometries["floor"] = floor_mesh
            total_vertices += len(floor_mesh.vertices)
            total_faces += len(floor_mesh.faces)

    # Ceiling as its own layer
    if include_ceiling and len(floor_points) >= 3:
        ceiling_mesh = _create_horizontal_plane(floor_points, y=height_m)
        if ceiling_mesh is not None:
            ceiling_mesh.visual = trimesh.visual.ColorVisuals(
                mesh=ceiling_mesh,
                face_colors=np.tile(WHITE_COLOR, (len(ceiling_mesh.faces), 1)),
            )
            geometries["ceiling"] = ceiling_mesh
            total_vertices += len(ceiling_mesh.vertices)
            total_faces += len(ceiling_mesh.faces)

    if not geometries:
        raise ValueError("No valid meshes could be generated from the provided walls.")

    # Export GLB with named geometries (each as independent layer)
    glb_bytes = _export_glb_scene(geometries)
    glb_base64 = base64.b64encode(glb_bytes).decode("ascii")

    # For OBJ export, combine all meshes (OBJ doesn't support the same named hierarchy)
    all_meshes = list(geometries.values())
    combined = trimesh.util.concatenate(all_meshes) if len(all_meshes) > 1 else all_meshes[0]
    obj_data, mtl_data = _export_obj_mtl(combined)

    return GenerateResponse(
        glb_base64=glb_base64,
        obj_data=obj_data,
        mtl_data=mtl_data,
        vertex_count=total_vertices,
        face_count=total_faces,
    )


def _create_wall_mesh(
    wall: WallSegment,
    height_m: float,
    default_thickness_mm: float,
    scale_value: float,
) -> Optional[trimesh.Trimesh]:
    """Create a box mesh for a single wall segment.

    The box is aligned with the wall centerline, with dimensions:
    - length: distance between (x1,y1) and (x2,y2) in metres + thickness extension
    - width: wall thickness in metres
    - height: wall height in metres

    CORNER JOIN FIX: Each wall is extended by half the wall thickness at each end.
    This ensures walls overlap at corners, creating clean joins instead of gaps.
    """
    # Convert to mm then to metres
    x1_m = wall.x1 * scale_value / 1000.0
    y1_m = wall.y1 * scale_value / 1000.0
    x2_m = wall.x2 * scale_value / 1000.0
    y2_m = wall.y2 * scale_value / 1000.0

    dx = x2_m - x1_m
    dy = y2_m - y1_m
    wall_length = math.hypot(dx, dy)

    if wall_length < 0.001:  # Less than 1mm - skip
        return None

    # Architectural drawings exaggerate wall thickness for visibility, so
    # pixel-measured thickness doesn't map to real-world thickness reliably.
    # Always use the user-specified default (typically 110mm).
    thickness_mm = default_thickness_mm
    thickness_m = thickness_mm / 1000.0

    # CORNER JOIN FIX: Extend wall length by half thickness on each end
    # This creates overlap at corners so walls join cleanly
    extension = thickness_m / 2.0
    extended_length = wall_length + thickness_m  # Add half thickness to each end

    # Create a box: length (X) x height (Y) x thickness (Z)
    # trimesh box extents are [X, Y, Z] where Y is vertical (up)
    box = trimesh.creation.box(
        extents=[extended_length, height_m, thickness_m],
    )

    # Compute rotation angle in XY plane
    # Note: In the 3D model, the floor plan X/Y map to 3D X/Z,
    # and Y (up) is the wall height dimension.
    angle = math.atan2(dy, dx)

    # Build transformation matrix:
    # 1. Rotate around Y axis to align with wall direction
    # 2. Translate to wall midpoint, elevated to half height
    mid_x = (x1_m + x2_m) / 2.0
    mid_z = (y1_m + y2_m) / 2.0
    mid_y = height_m / 2.0

    # Rotation around Y axis (vertical axis in 3D)
    rotation = trimesh.transformations.rotation_matrix(-angle, [0, 1, 0])
    translation = trimesh.transformations.translation_matrix([mid_x, mid_y, mid_z])

    transform = translation @ rotation
    box.apply_transform(transform)

    # Set white color
    box.visual = trimesh.visual.ColorVisuals(
        mesh=box,
        face_colors=np.tile(WHITE_COLOR, (len(box.faces), 1)),
    )

    return box


def _create_wall_mesh_from_boundary(
    boundary: dict,
    height_m: float,
    scale_value: float,
) -> Optional[trimesh.Trimesh]:
    """Create a wall mesh from exact boundary edges (no thickness guessing).

    The boundary contains the 4 corner points of the wall footprint.
    We manually extrude this quadrilateral upward to create the wall box.

    This function creates the mesh geometry directly without requiring
    external triangulation libraries.

    Args:
        boundary: Dict with 'corners' key containing [(x1,y1), (x2,y2), (x3,y3), (x4,y4)]
        height_m: Wall height in metres
        scale_value: Millimetres per coordinate unit

    Returns:
        A trimesh representing the wall, or None if invalid
    """
    corners = boundary.get('corners', [])
    if len(corners) < 4:
        return None

    # Convert corners to 3D vertices at floor level (Y=0)
    # Floor plan: X=right, Y=down
    # 3D model: X=right, Y=up, Z=forward
    bottom_verts = []
    for x, y in corners:
        x_m = x * scale_value / 1000.0
        z_m = y * scale_value / 1000.0
        bottom_verts.append([x_m, 0.0, z_m])  # Y=0 is floor level

    # Check if the quad is valid (has some area)
    v0 = np.array(bottom_verts[0])
    v1 = np.array(bottom_verts[1])
    v2 = np.array(bottom_verts[2])
    edge1 = v1 - v0
    edge2 = v2 - v0
    cross = np.cross(edge1, edge2)
    area = np.linalg.norm(cross) / 2

    if area < 1e-8:  # Degenerate quad
        return None

    # Create top vertices (same XZ, Y = height)
    top_verts = []
    for x_m, _, z_m in bottom_verts:
        top_verts.append([x_m, height_m, z_m])

    # Combine all vertices: bottom (0-3), top (4-7)
    vertices = np.array(bottom_verts + top_verts, dtype=np.float64)

    # Create faces for a box with quad footprint
    # Each face is 2 triangles
    faces = []

    # Bottom face (vertices 0,1,2,3) - facing down (-Y)
    faces.append([0, 2, 1])
    faces.append([0, 3, 2])

    # Top face (vertices 4,5,6,7) - facing up (+Y)
    faces.append([4, 5, 6])
    faces.append([4, 6, 7])

    # Side faces (4 sides of the wall)
    # Side 0-1: bottom 0,1 to top 4,5
    faces.append([0, 1, 5])
    faces.append([0, 5, 4])

    # Side 1-2: bottom 1,2 to top 5,6
    faces.append([1, 2, 6])
    faces.append([1, 6, 5])

    # Side 2-3: bottom 2,3 to top 6,7
    faces.append([2, 3, 7])
    faces.append([2, 7, 6])

    # Side 3-0: bottom 3,0 to top 7,4
    faces.append([3, 0, 4])
    faces.append([3, 4, 7])

    faces = np.array(faces, dtype=np.int64)

    try:
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)

        # Set white color
        mesh.visual = trimesh.visual.ColorVisuals(
            mesh=mesh,
            face_colors=np.tile(WHITE_COLOR, (len(mesh.faces), 1)),
        )

        return mesh

    except Exception as e:
        logger.warning("Failed to create wall mesh from boundary: %s", e)
        return None


def generate_mesh_from_boundaries(
    boundaries: list[dict],
    wall_height_mm: float = 2400.0,
    scale_value: float = 1.0,
    include_ceiling: bool = True,
    include_floor: bool = True,
) -> "GenerateResponse":
    """Generate a 3D white-card model from wall boundaries (exact geometry).

    This method uses the exact wall edges detected by LSD rather than
    guessing thickness from centerlines. Each wall is defined by its
    two boundary edges, giving us the precise footprint to extrude.

    Exports each element as an independent layer:
    - "wall_0", "wall_1", etc. for each wall
    - "floor" for the floor plane
    - "ceiling" for the ceiling plane

    Args:
        boundaries: Wall boundary dicts from extract_wall_boundaries_from_semantic_image()
        wall_height_mm: Floor-to-ceiling height in millimetres
        scale_value: Millimetres per coordinate unit
        include_ceiling: Whether to generate a ceiling plane
        include_floor: Whether to generate a floor plane

    Returns:
        GenerateResponse with base64-encoded GLB and OBJ+MTL text data
    """
    height_m = wall_height_mm / 1000.0

    # Build geometry dict - each element is an independent layer
    geometries: dict[str, trimesh.Trimesh] = {}
    total_vertices = 0
    total_faces = 0

    # Create each wall as a separate layer
    wall_index = 0
    for boundary in boundaries:
        wall_mesh = _create_wall_mesh_from_boundary(boundary, height_m, scale_value)
        if wall_mesh is not None:
            wall_mesh.visual = trimesh.visual.ColorVisuals(
                mesh=wall_mesh,
                face_colors=np.tile(WHITE_COLOR, (len(wall_mesh.faces), 1)),
            )
            geometries[f"wall_{wall_index}"] = wall_mesh
            total_vertices += len(wall_mesh.vertices)
            total_faces += len(wall_mesh.faces)
            wall_index += 1

    logger.info("Created %d wall layers from %d boundaries", wall_index, len(boundaries))

    # Collect all corner points for floor/ceiling
    floor_points = set()
    for boundary in boundaries:
        for x, y in boundary.get('corners', []):
            x_m = x * scale_value / 1000.0
            z_m = y * scale_value / 1000.0
            floor_points.add((round(x_m, 6), round(z_m, 6)))

    floor_points = list(floor_points)

    # Floor as its own layer
    if include_floor and len(floor_points) >= 3:
        floor_mesh = _create_horizontal_plane(floor_points, y=0.0, color=FLOOR_COLOR)
        if floor_mesh is not None:
            geometries["floor"] = floor_mesh
            total_vertices += len(floor_mesh.vertices)
            total_faces += len(floor_mesh.faces)

    # Ceiling as its own layer
    if include_ceiling and len(floor_points) >= 3:
        ceiling_mesh = _create_horizontal_plane(floor_points, y=height_m)
        if ceiling_mesh is not None:
            ceiling_mesh.visual = trimesh.visual.ColorVisuals(
                mesh=ceiling_mesh,
                face_colors=np.tile(WHITE_COLOR, (len(ceiling_mesh.faces), 1)),
            )
            geometries["ceiling"] = ceiling_mesh
            total_vertices += len(ceiling_mesh.vertices)
            total_faces += len(ceiling_mesh.faces)

    if not geometries:
        raise ValueError("No valid meshes could be generated from the provided boundaries.")

    # Export GLB with named geometries (each as independent layer)
    glb_bytes = _export_glb_scene(geometries)
    glb_base64 = base64.b64encode(glb_bytes).decode("ascii")

    # For OBJ export, combine all meshes
    all_meshes = list(geometries.values())
    combined = trimesh.util.concatenate(all_meshes) if len(all_meshes) > 1 else all_meshes[0]
    obj_data, mtl_data = _export_obj_mtl(combined)

    return GenerateResponse(
        glb_base64=glb_base64,
        obj_data=obj_data,
        mtl_data=mtl_data,
        vertex_count=total_vertices,
        face_count=total_faces,
    )


def generate_mesh_from_contours(
    contours: list[dict],
    wall_height_mm: float = 2400.0,
    scale_value: float = 1.0,
    include_ceiling: bool = True,
    include_floor: bool = True,
) -> GenerateResponse:
    """Generate a 3D white-card model from wall data.

    Supports TWO formats:
    1. CENTERLINE SEGMENTS (preferred): Each dict has x1, y1, x2, y2, thickness
       - Walls are rendered as boxes centered on the centerline
       - Clean, reliable approach with default wall thickness

    2. POLYGON CONTOURS (legacy): Each dict has 'points' array
       - Walls are extruded from polygon shapes
       - More complex, can produce artifacts

    The format is auto-detected based on the presence of 'x1' key.

    Exports each element as an independent layer:
    - "wall_0", "wall_1", etc. for each wall
    - "floor" for the floor plane
    - "ceiling" for the ceiling plane

    Args:
        contours: Wall data dicts from extract_wall_contours_from_semantic_image()
        wall_height_mm: Floor-to-ceiling height in millimetres
        scale_value: Millimetres per coordinate unit
        include_ceiling: Whether to generate a ceiling plane
        include_floor: Whether to generate a floor plane

    Returns:
        GenerateResponse with base64-encoded GLB and OBJ+MTL text data
    """
    wall_meshes: list[trimesh.Trimesh] = []
    height_m = wall_height_mm / 1000.0

    # Detect format: centerline segments have 'x1' key, polygon contours have 'points' key
    if contours and 'x1' in contours[0]:
        # CENTERLINE SEGMENT FORMAT
        logger.info("Using CENTERLINE approach: %d wall segments", len(contours))
        floor_points = _process_centerline_segments(
            contours, wall_meshes, height_m, wall_height_mm, scale_value
        )
    else:
        # POLYGON CONTOUR FORMAT (legacy)
        logger.info("Using POLYGON CONTOUR approach: %d contours", len(contours))
        floor_points = _process_polygon_contours(
            contours, wall_meshes, height_m, scale_value
        )

    # Build geometry dict - each element is an independent layer
    geometries: dict[str, trimesh.Trimesh] = {}
    total_vertices = 0
    total_faces = 0

    # Add each wall as a separate layer
    for i, wall_mesh in enumerate(wall_meshes):
        wall_mesh.visual = trimesh.visual.ColorVisuals(
            mesh=wall_mesh,
            face_colors=np.tile(WHITE_COLOR, (len(wall_mesh.faces), 1)),
        )
        geometries[f"wall_{i}"] = wall_mesh
        total_vertices += len(wall_mesh.vertices)
        total_faces += len(wall_mesh.faces)

    # Floor as its own layer
    if include_floor and len(floor_points) >= 3:
        floor_mesh = _create_horizontal_plane(list(floor_points), y=0.0, color=FLOOR_COLOR)
        if floor_mesh is not None:
            geometries["floor"] = floor_mesh
            total_vertices += len(floor_mesh.vertices)
            total_faces += len(floor_mesh.faces)

    # Ceiling as its own layer
    if include_ceiling and len(floor_points) >= 3:
        ceiling_mesh = _create_horizontal_plane(list(floor_points), y=height_m)
        if ceiling_mesh is not None:
            ceiling_mesh.visual = trimesh.visual.ColorVisuals(
                mesh=ceiling_mesh,
                face_colors=np.tile(WHITE_COLOR, (len(ceiling_mesh.faces), 1)),
            )
            geometries["ceiling"] = ceiling_mesh
            total_vertices += len(ceiling_mesh.vertices)
            total_faces += len(ceiling_mesh.faces)

    if not geometries:
        raise ValueError("No valid meshes could be generated from the provided data.")

    # Export GLB with named geometries (each as independent layer)
    glb_bytes = _export_glb_scene(geometries)
    glb_base64 = base64.b64encode(glb_bytes).decode("ascii")

    # For OBJ export, combine all meshes
    all_meshes = list(geometries.values())
    combined = trimesh.util.concatenate(all_meshes) if len(all_meshes) > 1 else all_meshes[0]
    obj_data, mtl_data = _export_obj_mtl(combined)

    return GenerateResponse(
        glb_base64=glb_base64,
        obj_data=obj_data,
        mtl_data=mtl_data,
        vertex_count=total_vertices,
        face_count=total_faces,
    )


def _process_centerline_segments(
    segments: list[dict],
    meshes: list[trimesh.Trimesh],
    height_m: float,
    wall_height_mm: float,
    scale_value: float,
) -> set[tuple[float, float]]:
    """Process centerline wall segments into 3D meshes.

    Each segment is a wall centerline with thickness. Creates box meshes
    for each wall segment using the existing _create_wall_mesh function.

    Args:
        segments: List of wall segment dicts with x1, y1, x2, y2, thickness
        meshes: List to append created meshes to
        height_m: Wall height in metres
        wall_height_mm: Wall height in mm (for default thickness)
        scale_value: Millimetres per coordinate unit

    Returns:
        Set of floor points for floor/ceiling generation
    """
    floor_points: set[tuple[float, float]] = set()

    for seg in segments:
        x1 = seg.get('x1', 0)
        y1 = seg.get('y1', 0)
        x2 = seg.get('x2', 0)
        y2 = seg.get('y2', 0)
        thickness = seg.get('thickness', 110.0)

        # Create WallSegment for existing _create_wall_mesh
        wall = WallSegment(
            x1=float(x1),
            y1=float(y1),
            x2=float(x2),
            y2=float(y2),
            thickness=thickness,
        )

        wall_mesh = _create_wall_mesh(wall, height_m, thickness, scale_value)
        if wall_mesh is not None:
            meshes.append(wall_mesh)

        # Collect floor points (wall corners with thickness, not just centerlines)
        x1_m = x1 * scale_value / 1000.0
        z1_m = y1 * scale_value / 1000.0
        x2_m = x2 * scale_value / 1000.0
        z2_m = y2 * scale_value / 1000.0

        thickness_m = thickness / 1000.0
        half_t = thickness_m / 2.0

        dx = x2_m - x1_m
        dz = z2_m - z1_m
        length = math.hypot(dx, dz)

        if length > 0.001:
            # Normalize direction
            dir_x = dx / length
            dir_z = dz / length
            # Perpendicular vector
            perp_x = -dir_z
            perp_z = dir_x
            # Extension for corner overlap
            ext_x = dir_x * half_t
            ext_z = dir_z * half_t

            # All 4 corners of wall box
            floor_points.add((round(x1_m - ext_x + perp_x * half_t, 6), round(z1_m - ext_z + perp_z * half_t, 6)))
            floor_points.add((round(x1_m - ext_x - perp_x * half_t, 6), round(z1_m - ext_z - perp_z * half_t, 6)))
            floor_points.add((round(x2_m + ext_x + perp_x * half_t, 6), round(z2_m + ext_z + perp_z * half_t, 6)))
            floor_points.add((round(x2_m + ext_x - perp_x * half_t, 6), round(z2_m + ext_z - perp_z * half_t, 6)))

    logger.info("Created %d wall meshes from centerline segments", len(meshes))
    return floor_points


def _process_polygon_contours(
    contours: list[dict],
    meshes: list[trimesh.Trimesh],
    height_m: float,
    scale_value: float,
) -> set[tuple[float, float]]:
    """Process polygon contours into 3D meshes (legacy approach).

    Args:
        contours: List of contour dicts with 'points' arrays
        meshes: List to append created meshes to
        height_m: Wall height in metres
        scale_value: Millimetres per coordinate unit

    Returns:
        Set of floor points for floor/ceiling generation
    """
    # Build index for quick lookup
    contour_by_idx = {c.get('contour_idx', i): c for i, c in enumerate(contours)}

    # Process OUTER contours only
    outer_contours = [c for c in contours if c.get('is_outer', True)]
    inner_contours = [c for c in contours if not c.get('is_outer', True)]

    logger.info("Processing %d outer contours, %d inner contours",
                len(outer_contours), len(inner_contours))

    for contour_data in outer_contours:
        points = contour_data.get('points', [])
        if len(points) < 3:
            continue

        # Get holes (inner contours that are children of this outer contour)
        children_indices = contour_data.get('children', [])
        holes = []
        for child_idx in children_indices:
            if child_idx in contour_by_idx:
                child_contour = contour_by_idx[child_idx]
                hole_points = child_contour.get('points', [])
                if len(hole_points) >= 3:
                    holes.append(hole_points)

        # Create wall mesh with holes
        wall_mesh = _create_wall_mesh_from_contour_with_holes(
            points, holes, height_m, scale_value
        )
        if wall_mesh is not None:
            meshes.append(wall_mesh)

    logger.info("Created %d wall meshes from %d outer contours",
                len(meshes), len(outer_contours))

    # Collect floor points
    floor_points: set[tuple[float, float]] = set()
    for contour_data in contours:
        for x, y in contour_data.get('points', []):
            x_m = x * scale_value / 1000.0
            z_m = y * scale_value / 1000.0
            floor_points.add((round(x_m, 6), round(z_m, 6)))

    return floor_points


def _create_wall_mesh_from_contour_with_holes(
    outer_points: list[tuple[int, int]],
    holes: list[list[tuple[int, int]]],
    height_m: float,
    scale_value: float,
) -> Optional[trimesh.Trimesh]:
    """Create SOLID wall mesh by extruding a polygon with holes.

    This creates the solid filled wall area by:
    1. Bottom cap: Triangulated polygon (outer minus holes) at Y=0
    2. Top cap: Triangulated polygon (outer minus holes) at Y=height
    3. Outer side faces: Connect outer contour perimeter bottom to top
    4. Hole side faces: Connect each hole perimeter bottom to top

    Uses earcut algorithm for polygon-with-holes triangulation.

    Args:
        outer_points: Outer boundary points [(x,y), ...]
        holes: List of hole point lists [[(x,y), ...], ...]
        height_m: Wall height in metres
        scale_value: Millimetres per coordinate unit

    Returns:
        A trimesh with solid wall geometry, or None if invalid
    """
    if len(outer_points) < 3:
        return None

    # Convert all points to metres (XZ plane in 3D)
    def to_3d_coords(points):
        return [(p[0] * scale_value / 1000.0, p[1] * scale_value / 1000.0) for p in points]

    outer_2d = to_3d_coords(outer_points)
    holes_2d = [to_3d_coords(h) for h in holes if len(h) >= 3]

    # Use earcut triangulation for polygon with holes
    cap_triangles, cap_vertices_2d = _earcut_triangulate_with_holes(outer_2d, holes_2d)

    logger.info("Earcut result: %d triangles, %d vertices (outer=%d pts, %d holes)",
                len(cap_triangles), len(cap_vertices_2d), len(outer_2d), len(holes_2d))

    if not cap_triangles:
        # Fallback: just create side walls without caps
        logger.warning("Earcut triangulation failed, creating side walls only (NO FILL)")
        return _create_side_walls_only(outer_points, holes, height_m, scale_value)

    # Build the mesh
    all_vertices = []
    all_faces = []

    # --- CAP VERTICES (shared between bottom and top) ---
    # Bottom cap vertices (Y=0)
    bottom_start = 0
    for x, z in cap_vertices_2d:
        all_vertices.append([x, 0.0, z])

    # Top cap vertices (Y=height)
    top_start = len(all_vertices)
    for x, z in cap_vertices_2d:
        all_vertices.append([x, height_m, z])

    # --- BOTTOM CAP FACES (facing down, -Y) ---
    for tri in cap_triangles:
        # Reverse winding for bottom face
        all_faces.append([bottom_start + tri[2], bottom_start + tri[1], bottom_start + tri[0]])

    # --- TOP CAP FACES (facing up, +Y) ---
    for tri in cap_triangles:
        all_faces.append([top_start + tri[0], top_start + tri[1], top_start + tri[2]])

    # --- SIDE FACES ---
    # We need to add side faces for the outer perimeter and each hole perimeter
    # These connect the bottom ring to the top ring

    def add_side_faces(points_2d, base_offset_bottom, base_offset_top):
        """Add side faces for a ring of vertices."""
        n = len(points_2d)
        for i in range(n):
            next_i = (i + 1) % n
            b0 = base_offset_bottom + i
            b1 = base_offset_bottom + next_i
            t0 = base_offset_top + i
            t1 = base_offset_top + next_i
            # Two triangles per quad
            all_faces.append([b0, b1, t1])
            all_faces.append([b0, t1, t0])

    # Track vertex indices for contours in the cap_vertices_2d array
    # The earcut flattening puts outer first, then holes in order
    outer_n = len(outer_2d)
    add_side_faces(outer_2d, bottom_start, top_start)

    hole_offset = outer_n
    for hole in holes_2d:
        hole_n = len(hole)
        # Holes have reversed winding for interior faces
        add_side_faces(hole, bottom_start + hole_offset, top_start + hole_offset)
        hole_offset += hole_n

    if len(all_faces) == 0:
        return None

    vertices = np.array(all_vertices, dtype=np.float64)
    faces = np.array(all_faces, dtype=np.int64)

    try:
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
        mesh.visual = trimesh.visual.ColorVisuals(
            mesh=mesh,
            face_colors=np.tile(WHITE_COLOR, (len(mesh.faces), 1)),
        )
        logger.info("Created SOLID wall mesh: %d vertices, %d faces (caps + sides = FILLED)",
                    len(mesh.vertices), len(mesh.faces))
        return mesh
    except Exception as e:
        logger.warning("Failed to create wall mesh with holes: %s", e)
        return None


def _create_side_walls_only(
    outer_points: list[tuple[int, int]],
    holes: list[list[tuple[int, int]]],
    height_m: float,
    scale_value: float,
) -> Optional[trimesh.Trimesh]:
    """Fallback: create only side walls without caps."""
    all_vertices = []
    all_faces = []
    vertex_offset = 0

    def add_wall_from_contour(points, offset):
        n = len(points)
        if n < 3:
            return offset
        bottom_verts = []
        for x, y in points:
            x_m = x * scale_value / 1000.0
            z_m = y * scale_value / 1000.0
            bottom_verts.append([x_m, 0.0, z_m])
        top_verts = [[v[0], height_m, v[2]] for v in bottom_verts]
        all_vertices.extend(bottom_verts)
        all_vertices.extend(top_verts)
        for i in range(n):
            next_i = (i + 1) % n
            all_faces.append([offset + i, offset + next_i, offset + n + next_i])
            all_faces.append([offset + i, offset + n + next_i, offset + n + i])
        return offset + 2 * n

    vertex_offset = add_wall_from_contour(outer_points, vertex_offset)
    for hole_points in holes:
        vertex_offset = add_wall_from_contour(hole_points, vertex_offset)

    if len(all_faces) == 0:
        return None

    vertices = np.array(all_vertices, dtype=np.float64)
    faces = np.array(all_faces, dtype=np.int64)

    try:
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
        mesh.visual = trimesh.visual.ColorVisuals(
            mesh=mesh,
            face_colors=np.tile(WHITE_COLOR, (len(mesh.faces), 1)),
        )
        return mesh
    except Exception as e:
        logger.warning("Failed to create side walls: %s", e)
        return None


def _validate_and_close_polygon(points: list[tuple[float, float]], min_edge_length: float = 0.001) -> list[tuple[float, float]]:
    """Validate and ensure a polygon is properly closed with no degenerate edges.

    Args:
        points: List of (x, y) tuples
        min_edge_length: Minimum allowed edge length (removes tiny edges)

    Returns:
        Cleaned, closed polygon points
    """
    if len(points) < 3:
        return points

    cleaned = []

    for i, pt in enumerate(points):
        # Skip if same as previous point (duplicate)
        if cleaned and abs(pt[0] - cleaned[-1][0]) < min_edge_length and abs(pt[1] - cleaned[-1][1]) < min_edge_length:
            continue
        cleaned.append(pt)

    # Ensure polygon is closed (first point connects to last)
    if len(cleaned) >= 3:
        first, last = cleaned[0], cleaned[-1]
        dist = ((first[0] - last[0])**2 + (first[1] - last[1])**2)**0.5
        # If not closed, the shape isn't valid for filling - don't add closing point,
        # just ensure we have a valid sequence
        if dist > min_edge_length:
            # Check if adding the first point would help close it
            # For earcut, we don't duplicate the first point - it assumes closure
            pass

    # Remove any remaining tiny edges
    final = []
    for i, pt in enumerate(cleaned):
        if i == 0:
            final.append(pt)
        else:
            prev = final[-1]
            edge_len = ((pt[0] - prev[0])**2 + (pt[1] - prev[1])**2)**0.5
            if edge_len >= min_edge_length:
                final.append(pt)

    # Check last edge back to first
    if len(final) >= 3:
        first, last = final[0], final[-1]
        edge_len = ((first[0] - last[0])**2 + (first[1] - last[1])**2)**0.5
        if edge_len < min_edge_length:
            # Last point too close to first, remove it
            final.pop()

    return final


def _compute_polygon_area(points: list[tuple[float, float]]) -> float:
    """Compute signed area of a polygon (positive = CCW, negative = CW)."""
    n = len(points)
    if n < 3:
        return 0.0
    area = 0.0
    for i in range(n):
        j = (i + 1) % n
        area += points[i][0] * points[j][1]
        area -= points[j][0] * points[i][1]
    return area / 2.0


def _earcut_triangulate_with_holes(
    outer: list[tuple[float, float]],
    holes: list[list[tuple[float, float]]],
) -> tuple[list[tuple[int, int, int]], list[tuple[float, float]]]:
    """Triangulate a polygon with holes using earcut algorithm.

    The earcut algorithm:
    1. Validate and close all polygons
    2. Flatten the polygon + holes into a single ring by adding bridge edges
    3. Triangulate the resulting simple polygon using ear clipping

    Args:
        outer: Outer polygon vertices [(x, y), ...]
        holes: List of hole polygons [[(x, y), ...], ...]

    Returns:
        (triangles, vertices) where triangles are index tuples into vertices
    """
    # Validate and clean the outer polygon
    outer = _validate_and_close_polygon(outer)

    if len(outer) < 3:
        logger.warning("Outer polygon has fewer than 3 points after validation")
        return [], []

    # Check if polygon has valid area
    area = _compute_polygon_area(outer)
    if abs(area) < 0.0001:  # Near-zero area = degenerate polygon
        logger.warning("Outer polygon has near-zero area (%.6f), skipping", area)
        return [], []

    # Validate holes
    valid_holes = []
    for hole in holes:
        cleaned_hole = _validate_and_close_polygon(hole)
        if len(cleaned_hole) >= 3:
            hole_area = _compute_polygon_area(cleaned_hole)
            if abs(hole_area) >= 0.0001:
                valid_holes.append(cleaned_hole)

    # Build flat vertex list: outer first, then all holes
    vertices = list(outer)
    hole_indices = []

    for hole in valid_holes:
        hole_indices.append(len(vertices))
        vertices.extend(hole)

    logger.debug("Earcut input: outer=%d pts (area=%.4f), %d holes, total=%d vertices",
                 len(outer), area, len(valid_holes), len(vertices))

    if not hole_indices:
        # No holes - simple polygon triangulation
        triangles = _ear_clip_triangulate(vertices)
        return triangles, vertices

    # Flatten polygon with holes into single ring
    flattened = _flatten_polygon_with_holes(vertices, len(outer), hole_indices)

    if not flattened or len(flattened) < 3:
        # Fallback to simple outer triangulation
        logger.warning("Flattening failed, falling back to outer-only triangulation")
        triangles = _ear_clip_triangulate(list(outer))
        return triangles, list(outer)

    # Triangulate the flattened polygon
    triangles = _ear_clip_triangulate_indexed(vertices, flattened)

    return triangles, vertices


def _flatten_polygon_with_holes(
    vertices: list[tuple[float, float]],
    outer_end: int,
    hole_starts: list[int],
) -> list[int]:
    """Flatten a polygon with holes into a single ring by adding bridges.

    This creates a simple polygon by connecting each hole to the outer ring
    (or to a previously connected hole) with a bridge edge.

    Args:
        vertices: All vertices (outer + holes concatenated)
        outer_end: Index where outer polygon ends
        hole_starts: Starting indices of each hole in vertices

    Returns:
        List of vertex indices forming the flattened simple polygon
    """
    # Start with the outer polygon indices
    result = list(range(outer_end))

    # Process each hole
    for hole_idx, hole_start in enumerate(hole_starts):
        # Find where this hole ends
        if hole_idx + 1 < len(hole_starts):
            hole_end = hole_starts[hole_idx + 1]
        else:
            hole_end = len(vertices)

        hole_size = hole_end - hole_start
        if hole_size < 3:
            continue

        # Find the rightmost point in the hole (for consistent bridging)
        rightmost_in_hole = hole_start
        for i in range(hole_start, hole_end):
            if vertices[i][0] > vertices[rightmost_in_hole][0]:
                rightmost_in_hole = i

        # Find the best point in the result to bridge to
        # Look for visible connection (simplified: closest point to the right)
        hole_point = vertices[rightmost_in_hole]
        best_bridge_pos = 0
        best_dist = float('inf')

        for i, idx in enumerate(result):
            v = vertices[idx]
            # Prefer points to the right of or near the hole point
            dist = abs(v[0] - hole_point[0]) + abs(v[1] - hole_point[1])
            if dist < best_dist:
                best_dist = dist
                best_bridge_pos = i

        # Insert the hole into the result at the bridge position
        # Bridge: outer_point -> hole_rightmost -> ... hole ... -> hole_rightmost -> outer_point
        hole_indices = []
        for i in range(hole_size):
            hole_indices.append(hole_start + ((rightmost_in_hole - hole_start + i) % hole_size))

        # Create the bridge: duplicate the bridge points
        bridge_outer_idx = result[best_bridge_pos]
        new_segment = [bridge_outer_idx] + hole_indices + [rightmost_in_hole, bridge_outer_idx]

        # Insert into result
        result = result[:best_bridge_pos + 1] + hole_indices + [rightmost_in_hole] + result[best_bridge_pos:]

    return result


def _ear_clip_triangulate_indexed(
    vertices: list[tuple[float, float]],
    indices: list[int],
) -> list[tuple[int, int, int]]:
    """Ear-clipping triangulation using an index list into vertices.

    Args:
        vertices: All vertex positions
        indices: Indices into vertices forming the polygon ring

    Returns:
        List of triangle tuples (i, j, k) as indices into vertices
    """
    n = len(indices)
    if n < 3:
        return []

    if n == 3:
        return [(indices[0], indices[1], indices[2])]

    # Work with the indices list
    idx_list = list(indices)
    triangles = []

    # Determine winding
    area = 0.0
    for i in range(len(idx_list)):
        j = (i + 1) % len(idx_list)
        p1 = vertices[idx_list[i]]
        p2 = vertices[idx_list[j]]
        area += p1[0] * p2[1] - p2[0] * p1[1]
    ccw = area > 0

    attempts = 0
    max_attempts = n * n * 2

    while len(idx_list) > 3 and attempts < max_attempts:
        attempts += 1
        ear_found = False

        for i in range(len(idx_list)):
            prev_i = (i - 1) % len(idx_list)
            next_i = (i + 1) % len(idx_list)

            prev_idx = idx_list[prev_i]
            curr_idx = idx_list[i]
            next_idx = idx_list[next_i]

            p0 = vertices[prev_idx]
            p1 = vertices[curr_idx]
            p2 = vertices[next_idx]

            # Check convexity
            cross = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
            if ccw and cross <= 0:
                continue
            if not ccw and cross >= 0:
                continue

            # Check if any other vertex is inside this triangle
            is_ear = True
            for j, idx in enumerate(idx_list):
                if idx in (prev_idx, curr_idx, next_idx):
                    continue
                if _point_in_triangle(vertices[idx], p0, p1, p2):
                    is_ear = False
                    break

            if is_ear:
                triangles.append((prev_idx, curr_idx, next_idx))
                idx_list.pop(i)
                ear_found = True
                break

        if not ear_found:
            break

    if len(idx_list) == 3:
        triangles.append((idx_list[0], idx_list[1], idx_list[2]))

    return triangles


def _create_wall_mesh_from_contour(
    points: list[tuple[int, int]],
    height_m: float,
    scale_value: float,
) -> Optional[trimesh.Trimesh]:
    """Create a SOLID wall mesh by extruding a contour polygon.

    The contour points define the wall footprint (the filled red area).
    We create a solid 3D shape by:
    1. Bottom cap face (triangulated polygon at Y=0)
    2. Top cap face (triangulated polygon at Y=height)
    3. Side faces connecting bottom to top perimeter

    Args:
        points: List of (x, y) coordinates defining the contour
        height_m: Wall height in metres
        scale_value: Millimetres per coordinate unit

    Returns:
        A trimesh representing the solid extruded wall, or None if invalid
    """
    if len(points) < 3:
        return None

    # Convert to 3D vertices at floor level
    # Floor plan: X=right, Y=down
    # 3D model: X=right, Y=up, Z=forward
    bottom_verts = []
    for x, y in points:
        x_m = x * scale_value / 1000.0
        z_m = y * scale_value / 1000.0
        bottom_verts.append([x_m, 0.0, z_m])

    # Create top vertices
    top_verts = []
    for x_m, _, z_m in bottom_verts:
        top_verts.append([x_m, height_m, z_m])

    n = len(points)
    vertices = np.array(bottom_verts + top_verts, dtype=np.float64)

    faces = []

    # --- BOTTOM CAP (filled polygon at Y=0) ---
    # Triangulate the polygon using ear-clipping or fan triangulation
    bottom_triangles = _triangulate_polygon_2d([(v[0], v[2]) for v in bottom_verts])
    for tri in bottom_triangles:
        # Reverse winding for bottom face (normal points down)
        faces.append([tri[2], tri[1], tri[0]])

    # --- TOP CAP (filled polygon at Y=height) ---
    for tri in bottom_triangles:
        # Top face indices are offset by n, normal winding (normal points up)
        faces.append([tri[0] + n, tri[1] + n, tri[2] + n])

    # --- SIDE FACES (connect bottom to top around the perimeter) ---
    for i in range(n):
        next_i = (i + 1) % n
        # Two triangles per side quad
        faces.append([i, next_i, next_i + n])
        faces.append([i, next_i + n, i + n])

    if len(faces) == 0:
        return None

    faces = np.array(faces, dtype=np.int64)

    try:
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)

        mesh.visual = trimesh.visual.ColorVisuals(
            mesh=mesh,
            face_colors=np.tile(WHITE_COLOR, (len(mesh.faces), 1)),
        )

        return mesh

    except Exception as e:
        logger.warning("Failed to create wall mesh from contour: %s", e)
        return None


def _triangulate_polygon_2d(points_2d: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Triangulate a 2D polygon into triangles.

    Uses ear-clipping algorithm for potentially concave polygons.
    Falls back to fan triangulation for simple convex shapes.

    Args:
        points_2d: List of (x, y) coordinates defining the polygon

    Returns:
        List of triangle tuples (i, j, k) as vertex indices
    """
    n = len(points_2d)
    if n < 3:
        return []

    if n == 3:
        return [(0, 1, 2)]

    # Try ear-clipping for potentially concave polygons
    triangles = _ear_clip_triangulate(points_2d)

    if triangles:
        return triangles

    # Fallback to simple fan triangulation (works for convex polygons)
    return [(0, i, i + 1) for i in range(1, n - 1)]


def _ear_clip_triangulate(points_2d: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Simple ear-clipping triangulation for 2D polygons.

    Args:
        points_2d: List of (x, y) coordinates

    Returns:
        List of triangle tuples (i, j, k) as vertex indices
    """
    n = len(points_2d)
    if n < 3:
        return []

    # Create index list
    indices = list(range(n))
    triangles = []

    # Determine polygon winding (CCW or CW)
    area = 0.0
    for i in range(n):
        j = (i + 1) % n
        area += points_2d[i][0] * points_2d[j][1]
        area -= points_2d[j][0] * points_2d[i][1]
    ccw = area > 0

    attempts = 0
    max_attempts = n * n  # Prevent infinite loop

    while len(indices) > 3 and attempts < max_attempts:
        attempts += 1
        ear_found = False

        for i in range(len(indices)):
            prev_i = (i - 1) % len(indices)
            next_i = (i + 1) % len(indices)

            prev_idx = indices[prev_i]
            curr_idx = indices[i]
            next_idx = indices[next_i]

            # Check if this is a valid ear
            if _is_ear(points_2d, indices, prev_i, i, next_i, ccw):
                triangles.append((prev_idx, curr_idx, next_idx))
                indices.pop(i)
                ear_found = True
                break

        if not ear_found:
            # No ear found, polygon might be degenerate
            break

    # Add remaining triangle
    if len(indices) == 3:
        triangles.append((indices[0], indices[1], indices[2]))

    return triangles


def _is_ear(
    points: list[tuple[float, float]],
    indices: list[int],
    prev_i: int,
    curr_i: int,
    next_i: int,
    ccw: bool,
) -> bool:
    """Check if the vertex at curr_i forms an ear (can be clipped)."""
    prev_idx = indices[prev_i]
    curr_idx = indices[curr_i]
    next_idx = indices[next_i]

    p0 = points[prev_idx]
    p1 = points[curr_idx]
    p2 = points[next_idx]

    # Check if the triangle has correct winding (convex vertex)
    cross = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])

    if ccw and cross <= 0:
        return False
    if not ccw and cross >= 0:
        return False

    # Check if any other vertex is inside this triangle
    for i, idx in enumerate(indices):
        if idx in (prev_idx, curr_idx, next_idx):
            continue

        if _point_in_triangle(points[idx], p0, p1, p2):
            return False

    return True


def _point_in_triangle(
    p: tuple[float, float],
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
) -> bool:
    """Check if point p is inside triangle abc using barycentric coordinates."""
    def sign(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])

    d1 = sign(p, a, b)
    d2 = sign(p, b, c)
    d3 = sign(p, c, a)

    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)

    return not (has_neg and has_pos)


def _collect_floor_points(
    walls: list[WallSegment],
    scale_value: float,
    wall_thickness_mm: float = 110.0,
) -> list[tuple[float, float]]:
    """Collect all wall corner points as floor plan points in metres.

    Returns unique 2D points (X, Z in 3D space) for floor/ceiling generation.
    Uses the outer corners of wall boxes (accounting for thickness) so the
    floor/ceiling convex hull properly encompasses all walls.
    """
    points: set[tuple[float, float]] = set()
    thickness_m = wall_thickness_mm / 1000.0
    half_thickness = thickness_m / 2.0

    for wall in walls:
        x1_m = wall.x1 * scale_value / 1000.0
        z1_m = wall.y1 * scale_value / 1000.0
        x2_m = wall.x2 * scale_value / 1000.0
        z2_m = wall.y2 * scale_value / 1000.0

        # Calculate wall direction and perpendicular
        dx = x2_m - x1_m
        dz = z2_m - z1_m
        length = math.hypot(dx, dz)

        if length < 0.001:
            continue

        # Normalize direction
        dir_x = dx / length
        dir_z = dz / length

        # Perpendicular vector (rotated 90 degrees)
        perp_x = -dir_z
        perp_z = dir_x

        # Corner extension (for overlap at corners)
        ext_x = dir_x * half_thickness
        ext_z = dir_z * half_thickness

        # Calculate all 4 corners of the wall box
        # Start point corners (extended backward)
        corner1 = (
            round(x1_m - ext_x + perp_x * half_thickness, 6),
            round(z1_m - ext_z + perp_z * half_thickness, 6),
        )
        corner2 = (
            round(x1_m - ext_x - perp_x * half_thickness, 6),
            round(z1_m - ext_z - perp_z * half_thickness, 6),
        )
        # End point corners (extended forward)
        corner3 = (
            round(x2_m + ext_x + perp_x * half_thickness, 6),
            round(z2_m + ext_z + perp_z * half_thickness, 6),
        )
        corner4 = (
            round(x2_m + ext_x - perp_x * half_thickness, 6),
            round(z2_m + ext_z - perp_z * half_thickness, 6),
        )

        points.add(corner1)
        points.add(corner2)
        points.add(corner3)
        points.add(corner4)

    return list(points)


def _create_horizontal_plane(
    points_2d: list[tuple[float, float]],
    y: float,
    color: list[int] | None = None,
) -> Optional[trimesh.Trimesh]:
    """Create a flat horizontal mesh (floor or ceiling) from the convex hull of 2D points.

    Args:
        points_2d: List of (x, z) coordinates in metres.
        y: Vertical position (0 for floor, wall_height for ceiling).

    Returns:
        A flat trimesh.Trimesh at the given Y height, or None if fewer than 3 points.
    """
    if len(points_2d) < 3:
        return None

    from shapely.geometry import MultiPoint

    mp = MultiPoint(points_2d)
    hull = mp.convex_hull

    if hull.is_empty or hull.geom_type == "Point" or hull.geom_type == "LineString":
        return None

    # Get hull coordinates (exterior ring)
    coords = list(hull.exterior.coords)
    if len(coords) < 4:  # shapely closes the ring, so need at least 4 (3 unique + close)
        return None

    # Remove closing duplicate
    coords = coords[:-1]

    # Create vertices in 3D
    vertices = np.array([[x, y, z] for x, z in coords], dtype=np.float64)

    # Fan triangulation from first vertex
    faces = []
    for i in range(1, len(coords) - 1):
        faces.append([0, i, i + 1])

    faces = np.array(faces, dtype=np.int64)

    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    face_color = color or WHITE_COLOR
    mesh.visual = trimesh.visual.ColorVisuals(
        mesh=mesh,
        face_colors=np.tile(face_color, (len(mesh.faces), 1)),
    )

    return mesh


def _export_glb(mesh: trimesh.Trimesh) -> bytes:
    """Export a trimesh to GLB binary format."""
    scene = trimesh.Scene(geometry={"model": mesh})
    buffer = io.BytesIO()
    scene.export(buffer, file_type="glb")
    return buffer.getvalue()


def _export_glb_scene(geometries: dict[str, trimesh.Trimesh]) -> bytes:
    """Export multiple named meshes to GLB binary format.

    Args:
        geometries: Dict mapping mesh names to trimesh objects.
                   Names like "floor", "ceiling", "walls" will be preserved in GLB.

    Returns:
        GLB binary data
    """
    scene = trimesh.Scene(geometry=geometries)
    buffer = io.BytesIO()
    scene.export(buffer, file_type="glb")
    return buffer.getvalue()


def _export_obj_mtl(mesh: trimesh.Trimesh) -> tuple[str, str]:
    """Export a trimesh to OBJ and MTL text format with white material."""
    mtl_data = (
        "# PlanPop 3D white-card material\n"
        "newmtl white_card\n"
        "Ka 1.0 1.0 1.0\n"
        "Kd 1.0 1.0 1.0\n"
        "Ks 0.1 0.1 0.1\n"
        "Ns 10.0\n"
        "d 1.0\n"
        "illum 2\n"
    )

    # Build OBJ manually to reference the MTL
    obj_lines = [
        "# PlanPop 3D white-card model",
        "mtllib model.mtl",
        "usemtl white_card",
        "",
    ]

    for v in mesh.vertices:
        obj_lines.append(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}")

    obj_lines.append("")

    # Compute vertex normals
    if mesh.vertex_normals is not None and len(mesh.vertex_normals) > 0:
        for vn in mesh.vertex_normals:
            obj_lines.append(f"vn {vn[0]:.6f} {vn[1]:.6f} {vn[2]:.6f}")
        obj_lines.append("")

        for face in mesh.faces:
            # OBJ uses 1-based indices
            f1, f2, f3 = face[0] + 1, face[1] + 1, face[2] + 1
            obj_lines.append(f"f {f1}//{f1} {f2}//{f2} {f3}//{f3}")
    else:
        for face in mesh.faces:
            f1, f2, f3 = face[0] + 1, face[1] + 1, face[2] + 1
            obj_lines.append(f"f {f1} {f2} {f3}")

    obj_data = "\n".join(obj_lines) + "\n"

    return obj_data, mtl_data


# ============================================================================
# SEMANTIC MESH GENERATION
# ============================================================================


def generate_mesh_semantic(
    elements: list,
    walls: list[WallSegment],
    wall_height_mm: float = 2400.0,
    wall_thickness_mm: float = 110.0,
    scale_value: float = 1.0,
    include_ceiling: bool = True,
    include_floor: bool = True,
    include_furniture: bool = False,
    include_fixtures: bool = False,
) -> GenerateResponse:
    """Generate 3D model from semantic elements with per-element heights.

    Creates appropriate geometry for each element type:
    - Walls: Full height extrusion using ELEMENT_HEIGHTS
    - Windows: Extruded at sill height (ELEMENT_BASE_HEIGHTS)
    - Doors: Full height openings
    - Furniture: Element-specific heights (if include_furniture=True)
    - Fixtures: Bathroom/kitchen fixtures (if include_fixtures=True)

    Exports each element as an independent layer:
    - "wall_0", "wall_1", etc. for each wall
    - "window_0", "window_1", etc. for each window
    - "furniture_0", "furniture_1", etc. for each furniture piece
    - "fixture_0", "fixture_1", etc. for each fixture
    - "floor" for the floor plane
    - "ceiling" for the ceiling plane

    Args:
        elements: List of SemanticElement objects from Gemini analysis
        walls: Fallback WallSegment list (used if no wall elements)
        wall_height_mm: Default wall height in millimeters
        wall_thickness_mm: Default wall thickness in millimeters
        scale_value: Millimeters per coordinate unit
        include_ceiling: Whether to generate ceiling
        include_floor: Whether to generate floor
        include_furniture: Whether to include furniture geometry
        include_fixtures: Whether to include bathroom/kitchen fixtures

    Returns:
        GenerateResponse with GLB and OBJ data
    """
    from app.services.semantic_colors import (
        ELEMENT_HEIGHTS,
        ELEMENT_BASE_HEIGHTS,
        STRUCTURAL_ELEMENTS,
        OPENING_ELEMENTS,
        FURNITURE_ELEMENTS,
        BATHROOM_ELEMENTS,
        KITCHEN_ELEMENTS,
    )

    # Build geometry dict - each element is an independent layer
    geometries: dict[str, trimesh.Trimesh] = {}
    total_vertices = 0
    total_faces = 0

    # Default height in metres
    default_height_m = wall_height_mm / 1000.0

    # Process wall elements from semantic analysis
    wall_elements = [e for e in elements if e.type in STRUCTURAL_ELEMENTS]
    wall_index = 0

    if wall_elements:
        for element in wall_elements:
            height_mm = ELEMENT_HEIGHTS.get(element.type, wall_height_mm)
            height_m = height_mm / 1000.0

            mesh = _create_element_mesh(
                element,
                height_m=height_m,
                base_height_m=0.0,
                thickness_mm=wall_thickness_mm,
                scale_value=scale_value,
            )
            if mesh is not None:
                mesh.visual = trimesh.visual.ColorVisuals(
                    mesh=mesh,
                    face_colors=np.tile(WHITE_COLOR, (len(mesh.faces), 1)),
                )
                geometries[f"wall_{wall_index}"] = mesh
                total_vertices += len(mesh.vertices)
                total_faces += len(mesh.faces)
                wall_index += 1
    else:
        # Fallback to WallSegment list
        for wall in walls:
            wall_mesh = _create_wall_mesh(wall, default_height_m, wall_thickness_mm, scale_value)
            if wall_mesh is not None:
                wall_mesh.visual = trimesh.visual.ColorVisuals(
                    mesh=wall_mesh,
                    face_colors=np.tile(WHITE_COLOR, (len(wall_mesh.faces), 1)),
                )
                geometries[f"wall_{wall_index}"] = wall_mesh
                total_vertices += len(wall_mesh.vertices)
                total_faces += len(wall_mesh.faces)
                wall_index += 1

    # Process openings (windows, doors) - these could be rendered as glass or voids
    opening_elements = [e for e in elements if e.type in OPENING_ELEMENTS]
    window_index = 0
    for element in opening_elements:
        height_mm = ELEMENT_HEIGHTS.get(element.type, 2100)
        base_mm = ELEMENT_BASE_HEIGHTS.get(element.type, 0)
        height_m = height_mm / 1000.0
        base_m = base_mm / 1000.0

        # For windows, create a thin glass-like plane
        if element.type == "window":
            mesh = _create_element_mesh(
                element,
                height_m=height_m,
                base_height_m=base_m,
                thickness_mm=10.0,  # Thin glass
                scale_value=scale_value,
                color=[200, 220, 255, 128],  # Semi-transparent blue
            )
            if mesh is not None:
                geometries[f"window_{window_index}"] = mesh
                total_vertices += len(mesh.vertices)
                total_faces += len(mesh.faces)
                window_index += 1

    # Process furniture if requested
    if include_furniture:
        furniture_elements = [e for e in elements if e.type in FURNITURE_ELEMENTS]
        furniture_index = 0
        for element in furniture_elements:
            height_mm = ELEMENT_HEIGHTS.get(element.type, 500)
            height_m = height_mm / 1000.0

            mesh = _create_element_mesh(
                element,
                height_m=height_m,
                base_height_m=0.0,
                thickness_mm=None,  # Use geometry directly
                scale_value=scale_value,
                color=[180, 180, 180, 255],  # Gray furniture
            )
            if mesh is not None:
                geometries[f"furniture_{furniture_index}"] = mesh
                total_vertices += len(mesh.vertices)
                total_faces += len(mesh.faces)
                furniture_index += 1

    # Process fixtures if requested
    if include_fixtures:
        fixture_types = BATHROOM_ELEMENTS + KITCHEN_ELEMENTS
        fixture_elements = [e for e in elements if e.type in fixture_types]
        fixture_index = 0
        for element in fixture_elements:
            height_mm = ELEMENT_HEIGHTS.get(element.type, 400)
            base_mm = ELEMENT_BASE_HEIGHTS.get(element.type, 0)
            height_m = height_mm / 1000.0
            base_m = base_mm / 1000.0

            mesh = _create_element_mesh(
                element,
                height_m=height_m,
                base_height_m=base_m,
                thickness_mm=None,
                scale_value=scale_value,
                color=[220, 220, 220, 255],  # Light gray fixtures
            )
            if mesh is not None:
                geometries[f"fixture_{fixture_index}"] = mesh
                total_vertices += len(mesh.vertices)
                total_faces += len(mesh.faces)
                fixture_index += 1

    # Collect floor points from all elements (with wall thickness for proper coverage)
    floor_points = _collect_floor_points(walls, scale_value, wall_thickness_mm)
    # Also add points from semantic elements
    for element in elements:
        if element.type in STRUCTURAL_ELEMENTS:
            points = _get_element_floor_points(element, scale_value)
            floor_points.extend(points)
    # Remove duplicates
    floor_points = list(set(floor_points))

    # Floor as its own layer
    if include_floor and len(floor_points) >= 3:
        floor_mesh = _create_horizontal_plane(floor_points, y=0.0, color=FLOOR_COLOR)
        if floor_mesh is not None:
            geometries["floor"] = floor_mesh
            total_vertices += len(floor_mesh.vertices)
            total_faces += len(floor_mesh.faces)

    # Ceiling as its own layer
    if include_ceiling and len(floor_points) >= 3:
        ceiling_mesh = _create_horizontal_plane(floor_points, y=default_height_m)
        if ceiling_mesh is not None:
            ceiling_mesh.visual = trimesh.visual.ColorVisuals(
                mesh=ceiling_mesh,
                face_colors=np.tile(WHITE_COLOR, (len(ceiling_mesh.faces), 1)),
            )
            geometries["ceiling"] = ceiling_mesh
            total_vertices += len(ceiling_mesh.vertices)
            total_faces += len(ceiling_mesh.faces)

    if not geometries:
        raise ValueError("No valid meshes could be generated from the provided elements.")

    # Export GLB with named geometries (each as independent layer)
    glb_bytes = _export_glb_scene(geometries)
    glb_base64 = base64.b64encode(glb_bytes).decode("ascii")

    # For OBJ export, combine all meshes
    all_meshes = list(geometries.values())
    combined = trimesh.util.concatenate(all_meshes) if len(all_meshes) > 1 else all_meshes[0]
    obj_data, mtl_data = _export_obj_mtl(combined)

    return GenerateResponse(
        glb_base64=glb_base64,
        obj_data=obj_data,
        mtl_data=mtl_data,
        vertex_count=total_vertices,
        face_count=total_faces,
    )


def _create_element_mesh(
    element,
    height_m: float,
    base_height_m: float,
    thickness_mm: Optional[float],
    scale_value: float,
    color: Optional[list[int]] = None,
) -> Optional[trimesh.Trimesh]:
    """Create a mesh from a SemanticElement.

    Supports polygon, rectangle, and line geometries.
    """
    geom = element.geometry
    geom_type = geom.get("type", "")

    if geom_type == "polygon":
        return _create_polygon_extrusion(
            geom.get("coordinates", []),
            height_m=height_m,
            base_height_m=base_height_m,
            scale_value=scale_value,
            color=color,
        )
    elif geom_type == "rectangle":
        x = geom.get("x", 0)
        y = geom.get("y", 0)
        w = geom.get("width", 0)
        h = geom.get("height", 0)
        if w > 0 and h > 0:
            # Convert rectangle to polygon
            coords = [
                [x, y],
                [x + w, y],
                [x + w, y + h],
                [x, y + h],
            ]
            return _create_polygon_extrusion(
                coords,
                height_m=height_m,
                base_height_m=base_height_m,
                scale_value=scale_value,
                color=color,
            )
    elif geom_type == "line":
        # Create a wall-like box from line
        x1 = geom.get("x1", 0)
        y1 = geom.get("y1", 0)
        x2 = geom.get("x2", 0)
        y2 = geom.get("y2", 0)
        thickness = thickness_mm or 110.0

        wall_segment = WallSegment(
            x1=float(x1),
            y1=float(y1),
            x2=float(x2),
            y2=float(y2),
            thickness=thickness,
        )
        return _create_wall_mesh_at_height(
            wall_segment,
            height_m=height_m,
            base_height_m=base_height_m,
            default_thickness_mm=thickness,
            scale_value=scale_value,
            color=color,
        )

    return None


def _create_polygon_extrusion(
    coords: list[list[float]],
    height_m: float,
    base_height_m: float,
    scale_value: float,
    color: Optional[list[int]] = None,
) -> Optional[trimesh.Trimesh]:
    """Create an extruded mesh from a 2D polygon.

    Args:
        coords: List of [x, y] coordinates in pixel space
        height_m: Extrusion height in metres
        base_height_m: Base height (Y position) in metres
        scale_value: mm per coordinate unit
        color: RGBA color

    Returns:
        Extruded trimesh or None
    """
    if len(coords) < 3:
        return None

    # Convert to metres: coords * scale_value / 1000
    polygon_2d = np.array(coords, dtype=np.float64)
    polygon_2d = polygon_2d * scale_value / 1000.0

    try:
        # Create 2D polygon and extrude
        from shapely.geometry import Polygon as ShapelyPolygon

        poly = ShapelyPolygon(polygon_2d)
        if not poly.is_valid or poly.is_empty:
            return None

        # Extrude the polygon
        mesh = trimesh.creation.extrude_polygon(poly, height=height_m)

        # The extrusion creates mesh at z=0 to z=height
        # We need to rotate so Z becomes Y (up) and translate to base height
        # Rotation: swap Y and Z (rotate around X by 90 degrees)
        rotation = trimesh.transformations.rotation_matrix(
            -math.pi / 2, [1, 0, 0]
        )
        mesh.apply_transform(rotation)

        # Translate up to base height
        if base_height_m != 0:
            translation = trimesh.transformations.translation_matrix(
                [0, base_height_m, 0]
            )
            mesh.apply_transform(translation)

        # Apply color
        face_color = color or WHITE_COLOR
        mesh.visual = trimesh.visual.ColorVisuals(
            mesh=mesh,
            face_colors=np.tile(face_color, (len(mesh.faces), 1)),
        )

        return mesh

    except Exception as e:
        logger.warning("Failed to extrude polygon: %s", e)
        return None


def _create_wall_mesh_at_height(
    wall: WallSegment,
    height_m: float,
    base_height_m: float,
    default_thickness_mm: float,
    scale_value: float,
    color: Optional[list[int]] = None,
) -> Optional[trimesh.Trimesh]:
    """Create a wall mesh at a specific base height (for windows, etc.).

    CORNER JOIN FIX: Walls are extended by half thickness at each end for clean joins.
    """
    # Convert to mm then to metres
    x1_m = wall.x1 * scale_value / 1000.0
    y1_m = wall.y1 * scale_value / 1000.0
    x2_m = wall.x2 * scale_value / 1000.0
    y2_m = wall.y2 * scale_value / 1000.0

    dx = x2_m - x1_m
    dy = y2_m - y1_m
    wall_length = math.hypot(dx, dy)

    if wall_length < 0.001:
        return None

    thickness_m = default_thickness_mm / 1000.0

    # CORNER JOIN FIX: Extend wall length by half thickness on each end
    extended_length = wall_length + thickness_m

    # Create box
    box = trimesh.creation.box(
        extents=[extended_length, height_m, thickness_m],
    )

    # Rotation and translation
    angle = math.atan2(dy, dx)
    mid_x = (x1_m + x2_m) / 2.0
    mid_z = (y1_m + y2_m) / 2.0
    mid_y = base_height_m + height_m / 2.0

    rotation = trimesh.transformations.rotation_matrix(-angle, [0, 1, 0])
    translation = trimesh.transformations.translation_matrix([mid_x, mid_y, mid_z])

    transform = translation @ rotation
    box.apply_transform(transform)

    face_color = color or WHITE_COLOR
    box.visual = trimesh.visual.ColorVisuals(
        mesh=box,
        face_colors=np.tile(face_color, (len(box.faces), 1)),
    )

    return box


def _get_element_floor_points(
    element,
    scale_value: float,
) -> list[tuple[float, float]]:
    """Get floor plan points from a semantic element."""
    points = []
    geom = element.geometry
    geom_type = geom.get("type", "")

    if geom_type == "polygon":
        coords = geom.get("coordinates", [])
        for x, y in coords:
            x_m = x * scale_value / 1000.0
            z_m = y * scale_value / 1000.0
            points.append((round(x_m, 6), round(z_m, 6)))

    elif geom_type == "rectangle":
        x = geom.get("x", 0)
        y = geom.get("y", 0)
        w = geom.get("width", 0)
        h = geom.get("height", 0)
        corners = [
            (x, y),
            (x + w, y),
            (x + w, y + h),
            (x, y + h),
        ]
        for px, py in corners:
            x_m = px * scale_value / 1000.0
            z_m = py * scale_value / 1000.0
            points.append((round(x_m, 6), round(z_m, 6)))

    elif geom_type == "line":
        x1 = geom.get("x1", 0)
        y1 = geom.get("y1", 0)
        x2 = geom.get("x2", 0)
        y2 = geom.get("y2", 0)
        points.append((round(x1 * scale_value / 1000.0, 6), round(y1 * scale_value / 1000.0, 6)))
        points.append((round(x2 * scale_value / 1000.0, 6), round(y2 * scale_value / 1000.0, 6)))

    return points
