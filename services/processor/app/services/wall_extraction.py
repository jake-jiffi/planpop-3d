"""
Production-grade wall extraction pipeline.

Multi-method extraction with geometry-based scoring and intelligent selection.
Optimized for speed and precision with LSD as the primary method.

Pipeline:
1. Runs 4 extraction methods (Graph, LSD, Hough, Bridged)
2. Scores each using geometry metrics (coverage, precision, chamfer, etc.)
3. Uses smart selection: LSD first if good, ensemble only when needed
4. Normalizes segments (merge collinear, split junctions, dedupe)

Method selection priority:
- LSD if score >= 0.77 (fast, high precision)
- Bridged if score >= 0.78 and 5%+ better than LSD (handles gaps)
- Best single method if score >= 0.85 or clear margin
- Ensemble fusion only when top methods are close (< 0.08 difference)
"""

import cv2
import numpy as np
import time
import logging
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
from skimage.morphology import skeletonize

from app.models.extraction_schemas import (
    Point, Segment, ScoreBreakdown, ExtractionMetadata, ExtractionResult
)
from app.services.skeleton_graph import (
    build_skeleton_graph, SkeletonGraph, GraphNode, GraphEdge,
    is_point_near_junction
)

logger = logging.getLogger(__name__)


# =============================================================================
# EXTRACTION METHODS
# =============================================================================

def extract_walls_graph(
    skeleton: np.ndarray,
    wall_mask: np.ndarray,
    scale_px_per_m: float = 100.0,
) -> List[Segment]:
    """
    Method A: Graph-based extraction with RANSAC line fitting.

    Build skeleton graph, fit line to each edge between junctions.
    This naturally produces segments at junction boundaries.

    Args:
        skeleton: Binary skeleton image
        wall_mask: Original wall mask for thickness estimation
        scale_px_per_m: Scale for thickness estimation

    Returns:
        List of wall segments
    """
    # Build skeleton graph
    graph = build_skeleton_graph(skeleton)

    segments = []
    min_path_length = max(5, int(0.1 * scale_px_per_m))  # 10cm minimum

    for edge in graph.edges:
        if len(edge.path_points) < min_path_length:
            continue

        # Fit line to path points using RANSAC-style approach
        points = np.array(edge.path_points, dtype=np.float32)

        # For short/medium paths, just connect endpoints
        if len(points) < 20:
            p1 = Point(float(points[0][0]), float(points[0][1]))
            p2 = Point(float(points[-1][0]), float(points[-1][1]))
        else:
            # Fit line using PCA for direction, project endpoints
            mean = np.mean(points, axis=0)
            _, _, vt = np.linalg.svd(points - mean)
            direction = vt[0]

            # Project first and last points onto fitted line
            proj_first = np.dot(points[0] - mean, direction)
            proj_last = np.dot(points[-1] - mean, direction)

            p1_coords = mean + proj_first * direction
            p2_coords = mean + proj_last * direction

            p1 = Point(float(p1_coords[0]), float(p1_coords[1]))
            p2 = Point(float(p2_coords[0]), float(p2_coords[1]))

        # Estimate thickness from wall mask
        thickness = _estimate_thickness(wall_mask, edge.path_points)

        segments.append(Segment(p1, p2, thickness))

    return segments


def extract_walls_lsd(
    skeleton: np.ndarray,
    min_length: float = 10.0,
) -> List[Segment]:
    """
    Method B: Line Segment Detector (LSD).

    LSD is more robust than HoughLinesP with fewer parameters.

    Args:
        skeleton: Binary skeleton image
        min_length: Minimum segment length

    Returns:
        List of wall segments
    """
    skeleton_uint8 = (skeleton > 0).astype(np.uint8) * 255

    # Create LSD detector
    lsd = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD)
    lines, widths, precs, nfa = lsd.detect(skeleton_uint8)

    if lines is None:
        return []

    segments = []
    for i, line in enumerate(lines):
        x1, y1, x2, y2 = line[0]
        length = np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

        if length >= min_length:
            width = widths[i][0] if widths is not None else 110.0
            segments.append(Segment.from_coords(x1, y1, x2, y2, width))

    return segments


def extract_walls_hough(
    skeleton: np.ndarray,
    scale_px_per_m: float = 100.0,
) -> List[Segment]:
    """
    Method C: HoughLinesP with scale-aware parameters.

    Args:
        skeleton: Binary skeleton image
        scale_px_per_m: Scale for adaptive parameters

    Returns:
        List of wall segments
    """
    # Scale-aware parameters
    min_length = max(15, int(0.3 * scale_px_per_m))  # 30cm or 15px minimum
    max_gap = max(10, int(0.15 * scale_px_per_m))    # 15cm or 10px gap

    skeleton_uint8 = (skeleton > 0).astype(np.uint8) * 255

    lines = cv2.HoughLinesP(
        skeleton_uint8,
        rho=1,
        theta=np.pi / 180,
        threshold=10,
        minLineLength=min_length,
        maxLineGap=max_gap
    )

    if lines is None:
        return []

    segments = []
    for line in lines:
        x1, y1, x2, y2 = line[0]
        segments.append(Segment.from_coords(x1, y1, x2, y2))

    return segments


def extract_walls_ridges(
    wall_mask: np.ndarray,
    scale_px_per_m: float = 100.0,
) -> List[Segment]:
    """
    Method D: Distance transform ridges.

    Use distance transform to find wall centerlines, then extract.

    Args:
        wall_mask: Binary wall mask
        scale_px_per_m: Scale for parameters

    Returns:
        List of wall segments
    """
    wall_mask_uint8 = (wall_mask > 0).astype(np.uint8) * 255

    # Compute distance transform
    dist = cv2.distanceTransform(wall_mask_uint8, cv2.DIST_L2, 5)

    # Find ridges via Laplacian (local maxima in perpendicular direction)
    laplacian = cv2.Laplacian(dist, cv2.CV_64F)
    ridges = (laplacian < -0.3) & (dist > 2)

    # Skeletonize ridges
    ridge_skeleton = skeletonize(ridges).astype(np.uint8) * 255

    # Extract lines using LSD
    return extract_walls_lsd(ridge_skeleton, min_length=max(10, int(0.2 * scale_px_per_m)))


def extract_walls_bridged(
    wall_mask: np.ndarray,
    scale_px_per_m: float = 100.0,
) -> List[Segment]:
    """
    Method E: Morphological closing to bridge gaps, then extract.

    Helps with fragmented walls (gaps from doors/windows).

    Args:
        wall_mask: Binary wall mask
        scale_px_per_m: Scale for kernel size

    Returns:
        List of wall segments
    """
    wall_mask_uint8 = (wall_mask > 0).astype(np.uint8) * 255

    # Scale-aware closing kernel (bridge ~50cm gaps)
    kernel_size = max(5, int(0.5 * scale_px_per_m))
    kernel = np.ones((kernel_size, kernel_size), np.uint8)

    # Close gaps
    closed = cv2.morphologyEx(wall_mask_uint8, cv2.MORPH_CLOSE, kernel)

    # Skeletonize and extract
    skeleton = skeletonize(closed > 0).astype(np.uint8) * 255

    return extract_walls_lsd(skeleton, min_length=max(10, int(0.2 * scale_px_per_m)))


def _estimate_thickness(
    wall_mask: np.ndarray,
    path_points: List[Tuple[int, int]],
    default: float = 110.0
) -> float:
    """
    Estimate wall thickness from mask using distance transform.

    Args:
        wall_mask: Binary wall mask
        path_points: Points along the wall centerline
        default: Default thickness if estimation fails

    Returns:
        Estimated thickness in pixels
    """
    if len(path_points) == 0:
        return default

    wall_mask_uint8 = (wall_mask > 0).astype(np.uint8) * 255
    dist = cv2.distanceTransform(wall_mask_uint8, cv2.DIST_L2, 5)

    # Sample distance at path points (thickness = 2 * distance)
    thicknesses = []
    h, w = wall_mask.shape

    for x, y in path_points:
        if 0 <= y < h and 0 <= x < w:
            d = dist[int(y), int(x)]
            if d > 0:
                thicknesses.append(d * 2)

    if thicknesses:
        return float(np.median(thicknesses))
    return default


# =============================================================================
# SEGMENT NORMALISATION
# =============================================================================

def merge_collinear_segments(
    segments: List[Segment],
    angle_tolerance: float = 5.0,
    gap_tolerance: float = 10.0,
) -> List[Segment]:
    """
    Merge segments that are collinear and close together.

    Args:
        segments: Input segments
        angle_tolerance: Max angle difference in degrees
        gap_tolerance: Max gap between segments to merge

    Returns:
        Merged segments
    """
    if len(segments) <= 1:
        return segments

    merged = []
    used = set()

    for i, seg1 in enumerate(segments):
        if i in used:
            continue

        # Find all segments collinear with seg1
        group = [seg1]
        used.add(i)

        for j, seg2 in enumerate(segments):
            if j in used:
                continue

            # Check angle similarity
            angle_diff = abs(seg1.angle_degrees() - seg2.angle_degrees())
            if angle_diff > 90:
                angle_diff = 180 - angle_diff

            if angle_diff > angle_tolerance:
                continue

            # Check if endpoints are close
            min_dist = min(
                seg1.p1.distance_to(seg2.p1),
                seg1.p1.distance_to(seg2.p2),
                seg1.p2.distance_to(seg2.p1),
                seg1.p2.distance_to(seg2.p2),
            )

            if min_dist <= gap_tolerance:
                group.append(seg2)
                used.add(j)

        # Merge group into single segment
        if len(group) == 1:
            merged.append(seg1)
        else:
            # Find extreme points
            all_points = []
            for seg in group:
                all_points.extend([seg.p1, seg.p2])

            # Fit line and project to extremes
            points_arr = np.array([[p.x, p.y] for p in all_points])
            mean = np.mean(points_arr, axis=0)
            _, _, vt = np.linalg.svd(points_arr - mean)
            direction = vt[0]

            # Project all points onto direction
            projections = np.dot(points_arr - mean, direction)
            min_proj = np.min(projections)
            max_proj = np.max(projections)

            p1 = mean + min_proj * direction
            p2 = mean + max_proj * direction

            avg_thickness = np.mean([seg.thickness for seg in group])
            merged.append(Segment(
                Point(float(p1[0]), float(p1[1])),
                Point(float(p2[0]), float(p2[1])),
                avg_thickness
            ))

    return merged


def split_at_junctions(
    segments: List[Segment],
    junctions: List[Point],
    snap_radius: float = 10.0,
) -> List[Segment]:
    """
    Split segments that pass through junctions.

    Args:
        segments: Input segments
        junctions: Junction points where splits should occur
        snap_radius: Radius to detect junction intersection

    Returns:
        Segments split at junctions
    """
    if not junctions:
        return segments

    result = []

    for seg in segments:
        # Check which junctions this segment passes near
        split_points = []

        for junction in junctions:
            # Check if junction is near the segment (but not at endpoints)
            dist_to_line = _point_to_segment_distance(junction, seg)

            if dist_to_line <= snap_radius:
                # Check it's not too close to endpoints
                dist_to_p1 = junction.distance_to(seg.p1)
                dist_to_p2 = junction.distance_to(seg.p2)

                if dist_to_p1 > snap_radius and dist_to_p2 > snap_radius:
                    # This junction is along the segment, not at endpoints
                    split_points.append(junction)

        if not split_points:
            result.append(seg)
            continue

        # Sort split points by position along segment
        direction = np.array([seg.p2.x - seg.p1.x, seg.p2.y - seg.p1.y])
        length = np.linalg.norm(direction)
        if length == 0:
            result.append(seg)
            continue

        direction = direction / length

        def projection(p: Point) -> float:
            return np.dot(
                np.array([p.x - seg.p1.x, p.y - seg.p1.y]),
                direction
            )

        split_points.sort(key=projection)

        # Create sub-segments
        current_start = seg.p1
        for split_pt in split_points:
            result.append(Segment(current_start, split_pt, seg.thickness))
            current_start = split_pt
        result.append(Segment(current_start, seg.p2, seg.thickness))

    return result


def remove_spurs(
    segments: List[Segment],
    min_length: float,
    junctions: List[Point],
) -> List[Segment]:
    """
    Remove short segments that are spurs (only connected at one end).

    Args:
        segments: Input segments
        min_length: Minimum length to keep
        junctions: Junction points

    Returns:
        Filtered segments
    """
    # Build endpoint connection map
    endpoint_count: Dict[Tuple[int, int], int] = {}
    snap_radius = min_length / 2

    for seg in segments:
        for ep in [seg.p1, seg.p2]:
            key = ep.to_int_tuple()
            # Check nearby endpoints
            found = False
            for other_key in list(endpoint_count.keys()):
                dist = np.sqrt((key[0] - other_key[0])**2 + (key[1] - other_key[1])**2)
                if dist < snap_radius:
                    endpoint_count[other_key] = endpoint_count.get(other_key, 0) + 1
                    found = True
                    break
            if not found:
                endpoint_count[key] = endpoint_count.get(key, 0) + 1

    # Keep segments that are either long enough or have endpoints connected
    result = []
    for seg in segments:
        if seg.length() >= min_length:
            result.append(seg)
            continue

        # Check if both endpoints are connected to something
        p1_connected = False
        p2_connected = False

        for key, count in endpoint_count.items():
            if count >= 2:  # At least 2 segments meet here
                if seg.p1.distance_to(Point(key[0], key[1])) < snap_radius:
                    p1_connected = True
                if seg.p2.distance_to(Point(key[0], key[1])) < snap_radius:
                    p2_connected = True

        # Also check junctions
        for j in junctions:
            if seg.p1.distance_to(j) < snap_radius:
                p1_connected = True
            if seg.p2.distance_to(j) < snap_radius:
                p2_connected = True

        if p1_connected and p2_connected:
            result.append(seg)

    return result


def deduplicate_segments(
    segments: List[Segment],
    distance_threshold: float = 5.0,
    angle_threshold: float = 10.0,
) -> List[Segment]:
    """
    Remove duplicate/overlapping segments.

    Args:
        segments: Input segments
        distance_threshold: Max distance between midpoints
        angle_threshold: Max angle difference

    Returns:
        Deduplicated segments
    """
    if len(segments) <= 1:
        return segments

    # Sort by length (keep longer segments)
    sorted_segs = sorted(segments, key=lambda s: s.length(), reverse=True)

    result = []
    for seg in sorted_segs:
        is_duplicate = False

        for kept in result:
            # Check angle
            angle_diff = abs(seg.angle_degrees() - kept.angle_degrees())
            if angle_diff > 90:
                angle_diff = 180 - angle_diff

            if angle_diff > angle_threshold:
                continue

            # Check midpoint distance
            mid_dist = seg.midpoint().distance_to(kept.midpoint())

            if mid_dist <= distance_threshold:
                # Check length overlap
                if seg.length() < kept.length() * 1.2:
                    is_duplicate = True
                    break

        if not is_duplicate:
            result.append(seg)

    return result


def normalise_segments(
    segments: List[Segment],
    junctions: List[Point],
    scale_px_per_m: float,
) -> List[Segment]:
    """
    Complete normalisation pipeline.

    Args:
        segments: Input segments
        junctions: Junction points from skeleton graph
        scale_px_per_m: Scale for thresholds

    Returns:
        Normalised segments
    """
    if not segments:
        return []

    min_length = max(5, int(0.2 * scale_px_per_m))   # 20cm minimum
    merge_gap = max(5, int(0.1 * scale_px_per_m))    # 10cm gap to merge

    # 1. Merge collinear
    segments = merge_collinear_segments(segments, angle_tolerance=5.0, gap_tolerance=merge_gap)

    # 2. Split at junctions
    segments = split_at_junctions(segments, junctions, snap_radius=merge_gap)

    # 3. Remove spurs
    segments = remove_spurs(segments, min_length, junctions)

    # 4. Deduplicate
    segments = deduplicate_segments(segments, distance_threshold=merge_gap)

    return segments


def _point_to_segment_distance(point: Point, seg: Segment) -> float:
    """Calculate perpendicular distance from point to segment."""
    x0, y0 = point.x, point.y
    x1, y1 = seg.p1.x, seg.p1.y
    x2, y2 = seg.p2.x, seg.p2.y

    dx = x2 - x1
    dy = y2 - y1

    if dx == 0 and dy == 0:
        return point.distance_to(seg.p1)

    t = max(0, min(1, ((x0 - x1) * dx + (y0 - y1) * dy) / (dx * dx + dy * dy)))

    proj_x = x1 + t * dx
    proj_y = y1 + t * dy

    return np.sqrt((x0 - proj_x) ** 2 + (y0 - proj_y) ** 2)


# =============================================================================
# GEOMETRY SCORING
# =============================================================================

def rasterise_segments(
    segments: List[Segment],
    shape: Tuple[int, int],
    thickness: int = 3,
) -> np.ndarray:
    """
    Rasterise segments to a binary mask.

    Args:
        segments: List of segments
        shape: Output shape (height, width)
        thickness: Line thickness

    Returns:
        Binary mask with segments drawn
    """
    mask = np.zeros(shape, dtype=np.uint8)

    for seg in segments:
        p1 = seg.p1.to_int_tuple()
        p2 = seg.p2.to_int_tuple()
        cv2.line(mask, p1, p2, 255, thickness)

    return mask


def compute_method_score(
    segments: List[Segment],
    skeleton: np.ndarray,
    wall_mask: np.ndarray,
    junctions: List[Point],
    scale_px_per_m: float,
) -> ScoreBreakdown:
    """
    Compute geometry-based score for a set of wall segments.

    Args:
        segments: Wall segments to score
        skeleton: Binary skeleton image
        wall_mask: Binary wall mask
        junctions: Junction points
        scale_px_per_m: Scale for thresholds

    Returns:
        ScoreBreakdown with all metrics
    """
    if not segments:
        return ScoreBreakdown()

    # Scale-aware radius
    r = max(3, int(10 / max(1, scale_px_per_m / 100)))

    # Rasterise segments
    segment_mask = rasterise_segments(segments, skeleton.shape, thickness=3)

    # Distance transform from segments
    segment_mask_inv = (segment_mask == 0).astype(np.uint8) * 255
    dist_to_segments = cv2.distanceTransform(segment_mask_inv, cv2.DIST_L2, 5)

    # 1. COVERAGE: % skeleton pixels within r pixels of segments
    skeleton_bool = skeleton > 0
    skeleton_pixels = np.sum(skeleton_bool)

    if skeleton_pixels > 0:
        covered = np.sum(dist_to_segments[skeleton_bool] <= r)
        coverage = float(covered) / float(skeleton_pixels)
    else:
        coverage = 0.0

    # 2. PRECISION: % segment pixels on wall mask
    wall_mask_bool = wall_mask > 0
    segment_pixels = np.sum(segment_mask > 0)

    if segment_pixels > 0:
        on_mask = np.sum((segment_mask > 0) & wall_mask_bool)
        precision = float(on_mask) / float(segment_pixels)
    else:
        precision = 0.0

    # 3. CHAMFER: mean distance from skeleton to nearest segment (normalised)
    if skeleton_pixels > 0:
        chamfer_raw = np.mean(dist_to_segments[skeleton_bool])
        chamfer = 1.0 - min(chamfer_raw / (r * 3), 1.0)
    else:
        chamfer = 0.0

    # 4. CONNECTIVITY: % endpoints at junctions
    endpoints = []
    for seg in segments:
        endpoints.extend([seg.p1, seg.p2])

    if endpoints and junctions:
        connected = 0
        for ep in endpoints:
            for j in junctions:
                if ep.distance_to(j) < r:
                    connected += 1
                    break
        connectivity = float(connected) / float(len(endpoints))
    else:
        connectivity = 0.5  # Neutral if no junctions

    # 5. SANITY: penalty for tiny segments, duplicates, jitter
    min_length = 0.3 * scale_px_per_m  # 30cm minimum wall
    tiny_count = sum(1 for s in segments if s.length() < min_length)

    # Angle jitter (std dev of angles)
    angles = [s.angle_degrees() for s in segments]
    if len(angles) > 1:
        # Cluster angles around 0/90/180 and compute spread
        jitter = min(np.std(angles) / 45.0, 1.0)
    else:
        jitter = 0.0

    sanity = 1.0 - (0.5 * tiny_count / max(1, len(segments)) + 0.5 * jitter)
    sanity = max(0.0, sanity)

    # 6. AXIS ALIGNMENT: bonus if >80% segments are H/V
    axis_aligned = sum(1 for s in segments if s.is_axis_aligned(tolerance=8))
    axis_alignment = float(axis_aligned) / float(max(1, len(segments)))

    return ScoreBreakdown(
        coverage=coverage,
        precision=precision,
        chamfer=chamfer,
        connectivity=connectivity,
        sanity=sanity,
        axis_alignment=axis_alignment,
    )


# =============================================================================
# ENSEMBLE FUSION
# =============================================================================

def ensemble_fusion(
    method_results: Dict[str, List[Segment]],
    method_scores: Dict[str, float],
    image_shape: Tuple[int, int],
    support_threshold: int = 2,
) -> List[Segment]:
    """
    Fuse segments from multiple methods.

    Keep segments supported by 2+ methods.

    Args:
        method_results: Dict of method name -> segments
        method_scores: Dict of method name -> total score
        image_shape: (height, width) for rasterisation
        support_threshold: Minimum methods supporting a pixel

    Returns:
        Fused segments
    """
    h, w = image_shape

    # Create confidence maps for each method
    total_conf = np.zeros((h, w), dtype=np.float32)

    for method, segments in method_results.items():
        score = float(method_scores.get(method, 0.5))  # Ensure Python float for cv2
        conf_map = np.zeros((h, w), dtype=np.float32)

        for seg in segments:
            p1 = seg.p1.to_int_tuple()
            p2 = seg.p2.to_int_tuple()
            cv2.line(conf_map, p1, p2, score, thickness=3)

        total_conf += conf_map

    # Threshold: keep pixels with support from 2+ methods
    min_conf = support_threshold * 0.4  # Allow lower-scored methods to contribute
    fused_mask = (total_conf >= min_conf).astype(np.uint8) * 255

    # Re-vectorise
    skeleton = skeletonize(fused_mask > 0).astype(np.uint8) * 255

    return extract_walls_lsd(skeleton, min_length=10)


# =============================================================================
# MAIN EXTRACTION PIPELINE
# =============================================================================

def extract_walls(
    wall_mask: np.ndarray,
    scale_px_per_m: float = 100.0,
    door_mask: Optional[np.ndarray] = None,
    window_mask: Optional[np.ndarray] = None,
) -> ExtractionResult:
    """
    Main wall extraction pipeline.

    Runs multiple extraction methods, scores each, and selects/fuses best results.

    Args:
        wall_mask: Binary wall mask (from semantic image)
        scale_px_per_m: Pixels per meter for scale-aware thresholds
        door_mask: Optional door mask for opening handling
        window_mask: Optional window mask for opening handling

    Returns:
        ExtractionResult with segments and metadata
    """
    start_time = time.time()

    # Ensure binary
    wall_mask_bool = wall_mask > 0
    wall_mask_uint8 = wall_mask_bool.astype(np.uint8) * 255

    # Skeletonize
    skeleton = skeletonize(wall_mask_bool).astype(np.uint8) * 255

    # Build skeleton graph for junctions
    graph = build_skeleton_graph(skeleton)
    junctions = graph.junction_points

    logger.info(f"Skeleton graph: {len(graph.junctions)} junctions, {len(graph.endpoints)} endpoints, {len(graph.edges)} edges")

    # Run all extraction methods
    method_results: Dict[str, List[Segment]] = {}
    method_scores: Dict[str, ScoreBreakdown] = {}

    # Method A: Graph-based
    try:
        segments_graph = extract_walls_graph(skeleton, wall_mask_uint8, scale_px_per_m)
        segments_graph = normalise_segments(segments_graph, junctions, scale_px_per_m)
        method_results['graph'] = segments_graph
        method_scores['graph'] = compute_method_score(
            segments_graph, skeleton, wall_mask_uint8, junctions, scale_px_per_m
        )
        logger.info(f"Graph method: {len(segments_graph)} segments, score={method_scores['graph'].total:.3f}")
    except Exception as e:
        logger.warning(f"Graph extraction failed: {e}")
        method_results['graph'] = []
        method_scores['graph'] = ScoreBreakdown()

    # Method B: LSD
    try:
        segments_lsd = extract_walls_lsd(skeleton, min_length=max(10, int(0.2 * scale_px_per_m)))
        segments_lsd = normalise_segments(segments_lsd, junctions, scale_px_per_m)
        method_results['lsd'] = segments_lsd
        method_scores['lsd'] = compute_method_score(
            segments_lsd, skeleton, wall_mask_uint8, junctions, scale_px_per_m
        )
        logger.info(f"LSD method: {len(segments_lsd)} segments, score={method_scores['lsd'].total:.3f}")
    except Exception as e:
        logger.warning(f"LSD extraction failed: {e}")
        method_results['lsd'] = []
        method_scores['lsd'] = ScoreBreakdown()

    # Method C: HoughLinesP
    try:
        segments_hough = extract_walls_hough(skeleton, scale_px_per_m)
        segments_hough = normalise_segments(segments_hough, junctions, scale_px_per_m)
        method_results['hough'] = segments_hough
        method_scores['hough'] = compute_method_score(
            segments_hough, skeleton, wall_mask_uint8, junctions, scale_px_per_m
        )
        logger.info(f"Hough method: {len(segments_hough)} segments, score={method_scores['hough'].total:.3f}")
    except Exception as e:
        logger.warning(f"Hough extraction failed: {e}")
        method_results['hough'] = []
        method_scores['hough'] = ScoreBreakdown()

    # Method D: Distance transform ridges - DISABLED (OpenCV compatibility issues)
    # This method fails on certain OpenCV versions and adds minimal value
    # Keeping the structure for potential future use
    method_results['ridges'] = []
    method_scores['ridges'] = ScoreBreakdown()

    # Method E: Bridged (morphological closing)
    try:
        segments_bridged = extract_walls_bridged(wall_mask_uint8, scale_px_per_m)
        segments_bridged = normalise_segments(segments_bridged, junctions, scale_px_per_m)
        method_results['bridged'] = segments_bridged
        method_scores['bridged'] = compute_method_score(
            segments_bridged, skeleton, wall_mask_uint8, junctions, scale_px_per_m
        )
        logger.info(f"Bridged method: {len(segments_bridged)} segments, score={method_scores['bridged'].total:.3f}")
    except Exception as e:
        logger.warning(f"Bridged extraction failed: {e}")
        method_results['bridged'] = []
        method_scores['bridged'] = ScoreBreakdown()

    # Select best method or use ensemble
    total_scores = {m: s.total for m, s in method_scores.items()}
    sorted_methods = sorted(total_scores.items(), key=lambda x: x[1], reverse=True)

    best_method, best_score = sorted_methods[0]
    second_method, second_score = sorted_methods[1] if len(sorted_methods) > 1 else (None, 0)

    ensemble_used = False

    # ==========================================================================
    # PRODUCTION DECISION LOGIC
    # Prefer LSD for speed and precision, use ensemble only when needed
    # ==========================================================================

    lsd_score = total_scores.get('lsd', 0)
    bridged_score = total_scores.get('bridged', 0)

    # Priority 1: LSD is fast and precise - use if score is good (0.77+ is reliable)
    if lsd_score >= 0.77:
        final_segments = method_results['lsd']
        method_used = 'lsd'
        logger.info(f"Using LSD (fast path): score={lsd_score:.3f}")

    # Priority 2: Bridged handles gaps well - prefer if significantly better than LSD
    elif bridged_score >= 0.78 and bridged_score > lsd_score + 0.05:
        final_segments = method_results['bridged']
        method_used = 'bridged'
        logger.info(f"Using bridged: score={bridged_score:.3f}")

    # Priority 3: Clear winner with high confidence
    elif best_score >= 0.85:
        final_segments = method_results[best_method]
        method_used = best_method
        logger.info(f"Clear winner: {best_method} score={best_score:.3f}")

    # Priority 4: Good enough with clear margin over second place
    elif best_score >= 0.65 and (best_score - second_score) >= 0.08:
        final_segments = method_results[best_method]
        method_used = best_method
        logger.info(f"Best method with margin: {best_method} score={best_score:.3f}")

    # Priority 5: Scores close - use ensemble fusion
    elif best_score >= 0.50 and second_score >= 0.45:
        # Filter out methods with very low scores from ensemble
        ensemble_methods = {m: segs for m, segs in method_results.items()
                          if total_scores.get(m, 0) >= 0.40 and len(segs) > 0}
        ensemble_score_map = {m: total_scores[m] for m in ensemble_methods}

        if len(ensemble_methods) >= 2:
            final_segments = ensemble_fusion(
                ensemble_methods, ensemble_score_map, wall_mask.shape[:2]
            )
            final_segments = normalise_segments(final_segments, junctions, scale_px_per_m)
            method_used = 'ensemble'
            ensemble_used = True
            logger.info(f"Using ensemble fusion ({len(ensemble_methods)} methods): {len(final_segments)} segments")
        else:
            final_segments = method_results[best_method]
            method_used = best_method

    # Priority 6: All methods poor - use best anyway with warning
    else:
        final_segments = method_results[best_method]
        method_used = best_method
        logger.warning(f"Low confidence extraction: {best_method} score={best_score:.3f}")

    # Compute final score
    final_score = compute_method_score(
        final_segments, skeleton, wall_mask_uint8, junctions, scale_px_per_m
    )

    # Build metadata
    processing_time = (time.time() - start_time) * 1000

    metadata = ExtractionMetadata(
        method_used=method_used,
        confidence=final_score.total,
        scores_by_method={m: s for m, s in method_scores.items()},
        winning_score=final_score,
        validation_passed=final_score.total >= 0.7,
        needs_manual_review=final_score.total < 0.6,
        method_segment_counts={m: len(segs) for m, segs in method_results.items()},
        ensemble_used=ensemble_used,
        processing_time_ms=processing_time,
        scale_px_per_m=scale_px_per_m,
    )

    logger.info(
        f"Extraction complete: {len(final_segments)} segments, "
        f"method={method_used}, confidence={final_score.total:.3f}, "
        f"time={processing_time:.1f}ms"
    )

    return ExtractionResult(segments=final_segments, metadata=metadata)
