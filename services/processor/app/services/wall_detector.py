"""Wall detection from raw line segments.

Merges collinear line segments, snaps near-horizontal/vertical lines,
filters noise, and measures wall thickness from the binary mask.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import numpy as np

from app.models.schemas import LineSegment, WallSegment

logger = logging.getLogger(__name__)

# Angle tolerance for considering two lines collinear (degrees)
ANGLE_TOLERANCE_DEG = 3.0

# Maximum perpendicular distance between collinear line midpoints (pixels)
MAX_COLLINEAR_DISTANCE = 8.0

# Maximum gap between endpoints of collinear segments to merge (pixels).
# Must be large enough to bridge door openings (~60-100px in typical plans).
MAX_MERGE_GAP = 120.0

# Snap near-H/V lines if within this many degrees of axis
SNAP_ANGLE_DEG = 3.0

# Minimum endpoint distance to consider two walls "connected"
CONNECTION_DISTANCE = 80.0


@dataclass
class _LineInfo:
    """Internal representation with pre-computed angle and length."""

    x1: float
    y1: float
    x2: float
    y2: float
    angle: float  # radians, normalised to [0, pi)
    length: float

    @staticmethod
    def from_segment(seg: LineSegment) -> "_LineInfo":
        dx = seg.x2 - seg.x1
        dy = seg.y2 - seg.y1
        length = math.hypot(dx, dy)
        angle = math.atan2(dy, dx) % math.pi
        return _LineInfo(
            x1=seg.x1, y1=seg.y1, x2=seg.x2, y2=seg.y2,
            angle=angle, length=length,
        )


def detect_walls(
    raw_lines: list[LineSegment],
    wall_mask: np.ndarray | None = None,
    default_thickness: float = 10.0,
) -> list[WallSegment]:
    """Detect wall segments from raw extracted lines.

    Strategy:
    1. Filter very short lines.
    2. Snap near-horizontal/vertical lines to exact axes.
    3. Merge collinear segments that are close together.
    4. Remove isolated segments (not connected to anything).
    5. Measure wall thickness from the binary mask.
    """
    if not raw_lines:
        return []

    infos = [_LineInfo.from_segment(seg) for seg in raw_lines if _line_length(seg) >= 5.0]

    if not infos:
        return []

    # Step 1: Filter short lines
    min_length = _compute_min_length(infos)
    infos = [li for li in infos if li.length >= min_length]

    if not infos:
        return []

    # Step 2: Snap near-H/V lines
    infos = _snap_to_axes(infos)

    # Step 3: Merge collinear segments
    infos = _merge_collinear(infos)

    # Step 4: Remove isolated segments
    infos = _remove_isolated(infos)

    if not infos:
        return []

    # Step 5: Build wall segments with measured thickness
    walls: list[WallSegment] = []
    for info in infos:
        thickness = default_thickness
        if wall_mask is not None:
            from app.services.image_parser import measure_wall_thickness

            measured = measure_wall_thickness(wall_mask, info.x1, info.y1, info.x2, info.y2)
            if measured > 2.0:
                thickness = measured

        walls.append(
            WallSegment(
                x1=info.x1,
                y1=info.y1,
                x2=info.x2,
                y2=info.y2,
                thickness=thickness,
            )
        )

    logger.info("Detected %d wall segments from %d raw lines", len(walls), len(raw_lines))
    return walls


def _line_length(seg: LineSegment) -> float:
    return math.hypot(seg.x2 - seg.x1, seg.y2 - seg.y1)


def _compute_min_length(infos: list[_LineInfo]) -> float:
    """Compute minimum length threshold to filter short lines.

    Uses a fraction of the median length, with a minimum floor.
    """
    lengths = [li.length for li in infos]
    median_length = float(np.median(lengths))
    # Keep lines at least 15% of median, minimum 15 pixels
    return max(15.0, median_length * 0.15)


def _snap_to_axes(infos: list[_LineInfo]) -> list[_LineInfo]:
    """Snap lines that are nearly horizontal or vertical to exact H/V."""
    snap_rad = math.radians(SNAP_ANGLE_DEG)
    result: list[_LineInfo] = []

    for li in infos:
        angle = li.angle

        # Near horizontal (angle near 0 or near pi)
        if angle < snap_rad or angle > math.pi - snap_rad:
            mid_y = (li.y1 + li.y2) / 2.0
            result.append(_LineInfo(
                x1=li.x1, y1=mid_y, x2=li.x2, y2=mid_y,
                angle=0.0, length=abs(li.x2 - li.x1),
            ))
        # Near vertical (angle near pi/2)
        elif abs(angle - math.pi / 2) < snap_rad:
            mid_x = (li.x1 + li.x2) / 2.0
            result.append(_LineInfo(
                x1=mid_x, y1=li.y1, x2=mid_x, y2=li.y2,
                angle=math.pi / 2, length=abs(li.y2 - li.y1),
            ))
        else:
            result.append(li)

    return result


def _angle_diff(a: float, b: float) -> float:
    """Compute the smallest angle difference between two angles in [0, pi)."""
    diff = abs(a - b)
    return min(diff, math.pi - diff)


def _merge_collinear(infos: list[_LineInfo]) -> list[_LineInfo]:
    """Merge collinear line segments that are close together.

    Two lines are collinear if they have the same angle, their midpoints
    are close in the perpendicular direction, and their projections overlap
    or have a small gap.
    """
    tolerance = math.radians(ANGLE_TOLERANCE_DEG)
    merged = True

    # Iterate until no more merges happen
    while merged:
        merged = False
        used = [False] * len(infos)
        new_infos: list[_LineInfo] = []

        for i in range(len(infos)):
            if used[i]:
                continue

            current = infos[i]
            used[i] = True

            # Try to merge with all subsequent lines
            for j in range(i + 1, len(infos)):
                if used[j]:
                    continue

                candidate = infos[j]

                # Check angle compatibility
                if _angle_diff(current.angle, candidate.angle) > tolerance:
                    continue

                # Check perpendicular distance
                perp_dist = _perpendicular_distance(current, candidate)
                if perp_dist is None or perp_dist > MAX_COLLINEAR_DISTANCE:
                    continue

                # Check projection overlap or gap
                gap = _projection_gap(current, candidate)
                if gap > MAX_MERGE_GAP:
                    continue

                # Merge: take the extreme endpoints
                current = _merge_two(current, candidate)
                used[j] = True
                merged = True

            new_infos.append(current)

        infos = new_infos

    return infos


def _perpendicular_distance(a: _LineInfo, b: _LineInfo) -> float | None:
    """Compute perpendicular distance between midpoint of b and supporting line of a."""
    dx = a.x2 - a.x1
    dy = a.y2 - a.y1
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return None

    nx = -dy / length
    ny = dx / length

    mx = (b.x1 + b.x2) / 2
    my = (b.y1 + b.y2) / 2

    vx = mx - a.x1
    vy = my - a.y1

    return abs(vx * nx + vy * ny)


def _projection_gap(a: _LineInfo, b: _LineInfo) -> float:
    """Compute the gap between two lines projected onto a's direction.

    Returns 0 if they overlap, positive value if there's a gap.
    """
    dx = a.x2 - a.x1
    dy = a.y2 - a.y1
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return float("inf")

    ux = dx / length
    uy = dy / length

    def project(x: float, y: float) -> float:
        return (x - a.x1) * ux + (y - a.y1) * uy

    a_min = min(project(a.x1, a.y1), project(a.x2, a.y2))
    a_max = max(project(a.x1, a.y1), project(a.x2, a.y2))
    b_min = min(project(b.x1, b.y1), project(b.x2, b.y2))
    b_max = max(project(b.x1, b.y1), project(b.x2, b.y2))

    if a_max < b_min:
        return b_min - a_max
    if b_max < a_min:
        return a_min - b_max
    return 0.0  # They overlap


def _merge_two(a: _LineInfo, b: _LineInfo) -> _LineInfo:
    """Merge two collinear lines by taking the extreme projected endpoints."""
    dx = a.x2 - a.x1
    dy = a.y2 - a.y1
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return b

    ux = dx / length
    uy = dy / length

    # Project all four endpoints onto a's direction
    origin_x, origin_y = a.x1, a.y1

    def project(x: float, y: float) -> float:
        return (x - origin_x) * ux + (y - origin_y) * uy

    points = [
        (a.x1, a.y1, project(a.x1, a.y1)),
        (a.x2, a.y2, project(a.x2, a.y2)),
        (b.x1, b.y1, project(b.x1, b.y1)),
        (b.x2, b.y2, project(b.x2, b.y2)),
    ]

    min_pt = min(points, key=lambda p: p[2])
    max_pt = max(points, key=lambda p: p[2])

    # Use the projected positions on a's line for clean collinear result
    new_x1 = origin_x + min_pt[2] * ux
    new_y1 = origin_y + min_pt[2] * uy
    new_x2 = origin_x + max_pt[2] * ux
    new_y2 = origin_y + max_pt[2] * uy

    new_length = math.hypot(new_x2 - new_x1, new_y2 - new_y1)
    new_angle = math.atan2(new_y2 - new_y1, new_x2 - new_x1) % math.pi

    return _LineInfo(
        x1=new_x1, y1=new_y1, x2=new_x2, y2=new_y2,
        angle=new_angle, length=new_length,
    )


def _remove_isolated(infos: list[_LineInfo]) -> list[_LineInfo]:
    """Remove short line segments that don't connect to at least one other segment.

    A line is connected if one of its endpoints is within CONNECTION_DISTANCE
    of another line's endpoint. Long segments (>= median length) are always kept
    even if isolated, since they likely represent real walls.
    """
    if len(infos) <= 2:
        return infos

    # Segments longer than the median are always kept
    lengths = [li.length for li in infos]
    median_length = float(np.median(lengths))

    connected = [False] * len(infos)
    dist_sq = CONNECTION_DISTANCE ** 2

    for i in range(len(infos)):
        # Long segments are always "connected"
        if infos[i].length >= median_length:
            connected[i] = True
            continue
        for j in range(i + 1, len(infos)):
            endpoints_i = [(infos[i].x1, infos[i].y1), (infos[i].x2, infos[i].y2)]
            endpoints_j = [(infos[j].x1, infos[j].y1), (infos[j].x2, infos[j].y2)]

            for pi in endpoints_i:
                for pj in endpoints_j:
                    d_sq = (pi[0] - pj[0]) ** 2 + (pi[1] - pj[1]) ** 2
                    if d_sq <= dist_sq:
                        connected[i] = True
                        connected[j] = True

    result = [infos[i] for i in range(len(infos)) if connected[i]]

    removed = len(infos) - len(result)
    if removed > 0:
        logger.info("Removed %d isolated wall segments", removed)

    return result
