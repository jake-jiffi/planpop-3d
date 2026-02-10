"""
Skeleton graph construction for wall extraction.

Converts a skeletonized wall mask into a graph structure where:
- Nodes are junctions (branch points) and endpoints
- Edges are paths between nodes (wall segments)

This enables graph-based wall extraction with proper junction handling.
"""

import numpy as np
import cv2
from typing import List, Tuple, Set, Dict, Optional
from dataclasses import dataclass
from collections import deque

from app.models.extraction_schemas import Point


@dataclass
class GraphNode:
    """A node in the skeleton graph (junction or endpoint)."""
    position: Point
    node_type: str  # 'junction', 'endpoint', 'corner'
    neighbors: int  # Number of skeleton neighbors (3+ = junction, 1 = endpoint)

    def to_tuple(self) -> Tuple[int, int]:
        return self.position.to_int_tuple()


@dataclass
class GraphEdge:
    """An edge in the skeleton graph (path between two nodes)."""
    start_node: GraphNode
    end_node: GraphNode
    path_points: List[Tuple[int, int]]  # All pixels along the path

    def length(self) -> float:
        """Calculate path length in pixels."""
        if len(self.path_points) < 2:
            return 0.0
        total = 0.0
        for i in range(len(self.path_points) - 1):
            p1, p2 = self.path_points[i], self.path_points[i + 1]
            total += np.sqrt((p2[0] - p1[0]) ** 2 + (p2[1] - p1[1]) ** 2)
        return total


@dataclass
class SkeletonGraph:
    """Complete skeleton graph structure."""
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    junctions: List[GraphNode]  # Subset: only junction nodes
    endpoints: List[GraphNode]  # Subset: only endpoint nodes

    @property
    def junction_points(self) -> List[Point]:
        """Get list of junction positions."""
        return [n.position for n in self.junctions]

    @property
    def endpoint_points(self) -> List[Point]:
        """Get list of endpoint positions."""
        return [n.position for n in self.endpoints]


def count_neighbors(skeleton: np.ndarray, y: int, x: int) -> int:
    """
    Count the number of 8-connected neighbors for a skeleton pixel.

    Args:
        skeleton: Binary skeleton image
        y, x: Pixel coordinates

    Returns:
        Number of neighboring skeleton pixels (0-8)
    """
    h, w = skeleton.shape
    count = 0

    for dy in [-1, 0, 1]:
        for dx in [-1, 0, 1]:
            if dy == 0 and dx == 0:
                continue
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and skeleton[ny, nx] > 0:
                count += 1

    return count


def find_graph_nodes(skeleton: np.ndarray) -> Tuple[List[GraphNode], List[GraphNode]]:
    """
    Find all junctions and endpoints in the skeleton.

    Junctions: pixels with 3+ neighbors (branch points)
    Endpoints: pixels with exactly 1 neighbor

    Args:
        skeleton: Binary skeleton image (0 or 255)

    Returns:
        Tuple of (junctions, endpoints)
    """
    skeleton_bool = skeleton > 0
    h, w = skeleton.shape

    junctions = []
    endpoints = []

    # Find all skeleton pixels
    skeleton_points = np.argwhere(skeleton_bool)

    for point in skeleton_points:
        y, x = point[0], point[1]
        neighbors = count_neighbors(skeleton_bool, y, x)

        if neighbors >= 3:
            # Junction (branch point)
            junctions.append(GraphNode(
                position=Point(float(x), float(y)),
                node_type='junction',
                neighbors=neighbors
            ))
        elif neighbors == 1:
            # Endpoint
            endpoints.append(GraphNode(
                position=Point(float(x), float(y)),
                node_type='endpoint',
                neighbors=neighbors
            ))
        # neighbors == 2 means a path pixel (not a node)

    # Cluster nearby junctions (within 3 pixels) to avoid duplicates
    junctions = _cluster_nearby_nodes(junctions, radius=3)

    return junctions, endpoints


def _cluster_nearby_nodes(nodes: List[GraphNode], radius: float) -> List[GraphNode]:
    """
    Merge nodes that are very close together into a single node.

    This handles cases where junctions create multiple detected points
    due to diagonal connections.
    """
    if not nodes:
        return []

    clustered = []
    used = set()

    for i, node in enumerate(nodes):
        if i in used:
            continue

        # Find all nodes within radius
        cluster = [node]
        used.add(i)

        for j, other in enumerate(nodes):
            if j in used:
                continue
            if node.position.distance_to(other.position) <= radius:
                cluster.append(other)
                used.add(j)

        # Create merged node at centroid
        if len(cluster) == 1:
            clustered.append(node)
        else:
            cx = sum(n.position.x for n in cluster) / len(cluster)
            cy = sum(n.position.y for n in cluster) / len(cluster)
            max_neighbors = max(n.neighbors for n in cluster)
            clustered.append(GraphNode(
                position=Point(cx, cy),
                node_type='junction',
                neighbors=max_neighbors
            ))

    return clustered


def trace_skeleton_paths(
    skeleton: np.ndarray,
    junctions: List[GraphNode],
    endpoints: List[GraphNode],
) -> List[GraphEdge]:
    """
    Trace paths along the skeleton between junctions and endpoints.

    Uses BFS from each node to find paths to other nodes.

    Args:
        skeleton: Binary skeleton image
        junctions: List of junction nodes
        endpoints: List of endpoint nodes

    Returns:
        List of GraphEdge objects representing paths between nodes
    """
    skeleton_bool = skeleton > 0
    h, w = skeleton.shape

    # Create lookup for node positions
    all_nodes = junctions + endpoints
    node_positions: Set[Tuple[int, int]] = set()
    node_lookup: Dict[Tuple[int, int], GraphNode] = {}

    for node in all_nodes:
        pos = node.to_tuple()
        node_positions.add(pos)
        node_lookup[pos] = node

    # Build a separate lookup for "near node" detection (radius 2)
    # This is used to check if we've reached a node, not for starting traces
    def is_near_node(pixel: Tuple[int, int], exclude_node: GraphNode) -> Optional[GraphNode]:
        """Check if pixel is within 2 pixels of any node except exclude_node."""
        px, py = pixel
        for node in all_nodes:
            if node is exclude_node:
                continue
            nx, ny = node.to_tuple()
            if abs(px - nx) <= 2 and abs(py - ny) <= 2:
                return node
        return None

    edges: List[GraphEdge] = []
    traced_pairs: Set[Tuple[Tuple[int, int], Tuple[int, int]]] = set()

    def get_neighbors(y: int, x: int) -> List[Tuple[int, int]]:
        """Get 8-connected skeleton neighbors."""
        neighbors = []
        for dy in [-1, 0, 1]:
            for dx in [-1, 0, 1]:
                if dy == 0 and dx == 0:
                    continue
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and skeleton_bool[ny, nx]:
                    neighbors.append((nx, ny))
        return neighbors

    # Trace from each node
    for start_node in all_nodes:
        start_pos = start_node.to_tuple()
        start_x, start_y = start_pos

        # Get initial neighbors to start tracing
        initial_neighbors = get_neighbors(start_y, start_x)

        for first_step in initial_neighbors:
            # Skip if we've already traced this edge
            if (start_pos, first_step) in traced_pairs:
                continue

            # BFS to find path to next node
            path = [start_pos, first_step]
            visited = {start_pos, first_step}
            current = first_step

            while True:
                cx, cy = current

                # Check if we've reached another node (excluding start node)
                reached_node = is_near_node(current, start_node)
                if reached_node is not None:
                    end_pos = reached_node.to_tuple()

                    # Avoid duplicate edges
                    pair_key = tuple(sorted([start_pos, end_pos]))
                    if pair_key not in traced_pairs:
                        edges.append(GraphEdge(
                            start_node=start_node,
                            end_node=reached_node,
                            path_points=path.copy()
                        ))
                        traced_pairs.add((start_pos, end_pos))
                        traced_pairs.add((end_pos, start_pos))
                    break

                # Find next unvisited neighbor
                neighbors = get_neighbors(cy, cx)
                next_pixel = None

                for nx, ny in neighbors:
                    if (nx, ny) not in visited:
                        next_pixel = (nx, ny)
                        break

                if next_pixel is None:
                    # Dead end (shouldn't happen often in clean skeletons)
                    break

                path.append(next_pixel)
                visited.add(next_pixel)
                current = next_pixel

                # Safety: prevent infinite loops
                if len(path) > h * w:
                    break

    return edges


def build_skeleton_graph(skeleton: np.ndarray) -> SkeletonGraph:
    """
    Build a complete skeleton graph from a skeletonized image.

    Args:
        skeleton: Binary skeleton image (from skimage.morphology.skeletonize)

    Returns:
        SkeletonGraph with nodes and edges
    """
    # Ensure binary
    skeleton_uint8 = (skeleton > 0).astype(np.uint8) * 255

    # Find nodes
    junctions, endpoints = find_graph_nodes(skeleton_uint8)

    # Trace edges
    edges = trace_skeleton_paths(skeleton_uint8, junctions, endpoints)

    return SkeletonGraph(
        nodes=junctions + endpoints,
        edges=edges,
        junctions=junctions,
        endpoints=endpoints,
    )


def visualize_graph(
    skeleton: np.ndarray,
    graph: SkeletonGraph,
    output_path: Optional[str] = None
) -> np.ndarray:
    """
    Create a visualization of the skeleton graph for debugging.

    Args:
        skeleton: Original skeleton image
        graph: SkeletonGraph to visualize
        output_path: Optional path to save image

    Returns:
        BGR image with visualization
    """
    # Create color image
    if len(skeleton.shape) == 2:
        vis = cv2.cvtColor(
            (skeleton > 0).astype(np.uint8) * 100,
            cv2.COLOR_GRAY2BGR
        )
    else:
        vis = skeleton.copy()

    # Draw edges (paths) in green
    for edge in graph.edges:
        for i in range(len(edge.path_points) - 1):
            p1 = edge.path_points[i]
            p2 = edge.path_points[i + 1]
            cv2.line(vis, p1, p2, (0, 255, 0), 1)

    # Draw junctions in red (larger circles)
    for junction in graph.junctions:
        pos = junction.to_tuple()
        cv2.circle(vis, pos, 4, (0, 0, 255), -1)

    # Draw endpoints in blue (smaller circles)
    for endpoint in graph.endpoints:
        pos = endpoint.to_tuple()
        cv2.circle(vis, pos, 3, (255, 0, 0), -1)

    if output_path:
        cv2.imwrite(output_path, vis)

    return vis


def find_nearest_junction(
    point: Point,
    junctions: List[GraphNode],
    max_distance: float = float('inf')
) -> Optional[GraphNode]:
    """
    Find the nearest junction to a given point.

    Args:
        point: Query point
        junctions: List of junction nodes
        max_distance: Maximum distance to consider

    Returns:
        Nearest junction within max_distance, or None
    """
    if not junctions:
        return None

    min_dist = float('inf')
    nearest = None

    for junction in junctions:
        dist = point.distance_to(junction.position)
        if dist < min_dist and dist <= max_distance:
            min_dist = dist
            nearest = junction

    return nearest


def is_point_near_junction(
    point: Point,
    junctions: List[GraphNode],
    radius: float
) -> bool:
    """
    Check if a point is within radius of any junction.

    Args:
        point: Query point
        junctions: List of junction nodes
        radius: Search radius

    Returns:
        True if point is near a junction
    """
    for junction in junctions:
        if point.distance_to(junction.position) <= radius:
            return True
    return False
