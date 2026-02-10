"""
Data models for wall extraction pipeline.

Defines Segment, ScoreBreakdown, ExtractionMetadata, and ExtractionResult
for the multi-method wall extraction system.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import numpy as np


@dataclass
class Point:
    """A 2D point."""
    x: float
    y: float

    def __iter__(self):
        return iter((self.x, self.y))

    def to_tuple(self) -> Tuple[float, float]:
        return (self.x, self.y)

    def to_int_tuple(self) -> Tuple[int, int]:
        return (int(round(self.x)), int(round(self.y)))

    def distance_to(self, other: 'Point') -> float:
        return np.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


@dataclass
class Segment:
    """
    A wall segment with start point, end point, and optional thickness.
    """
    p1: Point
    p2: Point
    thickness: float = 110.0  # Default wall thickness in mm

    @classmethod
    def from_coords(
        cls,
        x1: float, y1: float,
        x2: float, y2: float,
        thickness: float = 110.0
    ) -> 'Segment':
        """Create segment from coordinate values."""
        return cls(Point(x1, y1), Point(x2, y2), thickness)

    @classmethod
    def from_tuple(
        cls,
        coords: Tuple[float, float, float, float],
        thickness: float = 110.0
    ) -> 'Segment':
        """Create segment from (x1, y1, x2, y2) tuple."""
        return cls(Point(coords[0], coords[1]), Point(coords[2], coords[3]), thickness)

    def length(self) -> float:
        """Calculate segment length in pixels."""
        return self.p1.distance_to(self.p2)

    def angle_degrees(self) -> float:
        """Calculate angle in degrees (0-180 range)."""
        dx = self.p2.x - self.p1.x
        dy = self.p2.y - self.p1.y
        angle = np.degrees(np.arctan2(dy, dx))
        # Normalize to 0-180 range
        if angle < 0:
            angle += 180
        if angle >= 180:
            angle -= 180
        return angle

    def is_horizontal(self, tolerance: float = 8.0) -> bool:
        """Check if segment is approximately horizontal."""
        angle = self.angle_degrees()
        return angle <= tolerance or angle >= (180 - tolerance)

    def is_vertical(self, tolerance: float = 8.0) -> bool:
        """Check if segment is approximately vertical."""
        angle = self.angle_degrees()
        return abs(angle - 90) <= tolerance

    def is_axis_aligned(self, tolerance: float = 8.0) -> bool:
        """Check if segment is horizontal or vertical."""
        return self.is_horizontal(tolerance) or self.is_vertical(tolerance)

    def midpoint(self) -> Point:
        """Get the midpoint of the segment."""
        return Point(
            (self.p1.x + self.p2.x) / 2,
            (self.p1.y + self.p2.y) / 2
        )

    def to_tuple(self) -> Tuple[float, float, float, float]:
        """Convert to (x1, y1, x2, y2) tuple."""
        return (self.p1.x, self.p1.y, self.p2.x, self.p2.y)

    def to_int_tuple(self) -> Tuple[int, int, int, int]:
        """Convert to integer (x1, y1, x2, y2) tuple."""
        return (
            int(round(self.p1.x)),
            int(round(self.p1.y)),
            int(round(self.p2.x)),
            int(round(self.p2.y))
        )

    def endpoints(self) -> List[Point]:
        """Get list of endpoints."""
        return [self.p1, self.p2]


@dataclass
class ScoreBreakdown:
    """
    Breakdown of geometry-based scoring for wall extraction.

    All scores are in [0, 1] range where 1 is best.
    """
    coverage: float = 0.0       # % skeleton pixels within r of segments
    precision: float = 0.0      # % segment pixels on wall mask
    chamfer: float = 0.0        # Normalized chamfer distance (inverted)
    connectivity: float = 0.0   # % endpoints at junctions
    sanity: float = 0.0         # Penalty for tiny/duplicate/jittery segments
    axis_alignment: float = 0.0 # Bonus for H/V aligned segments

    # Weights for combining scores
    WEIGHT_COVERAGE: float = 0.25
    WEIGHT_PRECISION: float = 0.20
    WEIGHT_CHAMFER: float = 0.20
    WEIGHT_CONNECTIVITY: float = 0.15
    WEIGHT_SANITY: float = 0.10
    WEIGHT_AXIS_ALIGNMENT: float = 0.10

    @property
    def total(self) -> float:
        """Calculate weighted total score."""
        return (
            self.WEIGHT_COVERAGE * self.coverage +
            self.WEIGHT_PRECISION * self.precision +
            self.WEIGHT_CHAMFER * self.chamfer +
            self.WEIGHT_CONNECTIVITY * self.connectivity +
            self.WEIGHT_SANITY * self.sanity +
            self.WEIGHT_AXIS_ALIGNMENT * self.axis_alignment
        )

    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary for JSON serialization."""
        return {
            'coverage': self.coverage,
            'precision': self.precision,
            'chamfer': self.chamfer,
            'connectivity': self.connectivity,
            'sanity': self.sanity,
            'axis_alignment': self.axis_alignment,
            'total': self.total,
        }


@dataclass
class ExtractionMetadata:
    """
    Metadata from wall extraction including method used and scores.
    """
    # Winning method info
    method_used: str = ''                    # 'graph', 'lsd', 'hough', 'ensemble'
    confidence: float = 0.0                  # Total score in [0, 1]

    # Score breakdown
    scores_by_method: Dict[str, ScoreBreakdown] = field(default_factory=dict)
    winning_score: Optional[ScoreBreakdown] = None

    # Validation status
    validation_passed: bool = False          # confidence > 0.7
    needs_manual_review: bool = True         # confidence < 0.6

    # Debug info
    method_segment_counts: Dict[str, int] = field(default_factory=dict)
    ensemble_used: bool = False
    processing_time_ms: float = 0.0

    # Scale info
    scale_px_per_m: float = 100.0            # Pixels per meter

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'method_used': self.method_used,
            'confidence': self.confidence,
            'scores_by_method': {
                k: v.to_dict() for k, v in self.scores_by_method.items()
            },
            'winning_score': self.winning_score.to_dict() if self.winning_score else None,
            'validation_passed': self.validation_passed,
            'needs_manual_review': self.needs_manual_review,
            'method_segment_counts': self.method_segment_counts,
            'ensemble_used': self.ensemble_used,
            'processing_time_ms': self.processing_time_ms,
            'scale_px_per_m': self.scale_px_per_m,
        }


@dataclass
class ExtractionResult:
    """
    Complete result from wall extraction pipeline.
    """
    segments: List[Segment]
    metadata: ExtractionMetadata

    @property
    def wall_count(self) -> int:
        """Number of wall segments extracted."""
        return len(self.segments)

    @property
    def confidence(self) -> float:
        """Shortcut to metadata confidence."""
        return self.metadata.confidence

    @property
    def needs_review(self) -> bool:
        """Shortcut to check if manual review needed."""
        return self.metadata.needs_manual_review

    def to_wall_tuples(self) -> List[Tuple[float, float, float, float, float]]:
        """
        Convert to list of (x1, y1, x2, y2, thickness) tuples.
        This is the format expected by the mesh generator.
        """
        return [
            (seg.p1.x, seg.p1.y, seg.p2.x, seg.p2.y, seg.thickness)
            for seg in self.segments
        ]

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'wall_count': self.wall_count,
            'segments': [
                {
                    'x1': seg.p1.x,
                    'y1': seg.p1.y,
                    'x2': seg.p2.x,
                    'y2': seg.p2.y,
                    'thickness': seg.thickness,
                    'length': seg.length(),
                    'angle': seg.angle_degrees(),
                }
                for seg in self.segments
            ],
            'metadata': self.metadata.to_dict(),
        }
