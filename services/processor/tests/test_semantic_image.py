"""
Test wall extraction on the actual semantic-image.png from test_samples.
"""

import numpy as np
import cv2
import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.wall_extraction import extract_walls
from app.services.gemini_preprocessor import extract_walls_from_semantic_image


def run_extraction_on_semantic_image():
    """Run extraction pipeline on test_samples/semantic-image.png."""
    print("=" * 80)
    print("SEMANTIC IMAGE WALL EXTRACTION TEST")
    print("=" * 80)

    # Load the actual semantic image
    image_path = Path(__file__).parent.parent.parent.parent / "test_samples" / "semantic-image.png"
    print(f"\n1. Loading image: {image_path}")

    if not image_path.exists():
        print(f"   ERROR: File not found at {image_path}")
        return None

    semantic_img = cv2.imread(str(image_path))
    if semantic_img is None:
        print(f"   ERROR: Could not read image")
        return None

    print(f"   Image size: {semantic_img.shape}")

    # Extract wall mask (red channel)
    print("\n2. Extracting wall mask from semantic image...")

    # Red walls: high red, low green, low blue
    # In BGR (OpenCV format): low B, low G, high R
    # With tolerance for compression artifacts
    MAX_GREEN_FOR_WALL = 60
    MAX_BLUE_FOR_WALL = 100
    tolerance = 25

    lower = np.array([0, 0, max(0, 255 - tolerance)], dtype=np.uint8)
    upper = np.array([MAX_BLUE_FOR_WALL, MAX_GREEN_FOR_WALL, 255], dtype=np.uint8)

    wall_mask = cv2.inRange(semantic_img, lower, upper)

    # Clean up mask
    kernel = np.ones((3, 3), np.uint8)
    wall_mask = cv2.morphologyEx(wall_mask, cv2.MORPH_CLOSE, kernel)
    wall_mask = cv2.morphologyEx(wall_mask, cv2.MORPH_OPEN, kernel)

    # Bridge gaps
    gap_kernel = np.ones((5, 5), np.uint8)
    wall_mask = cv2.dilate(wall_mask, gap_kernel, iterations=1)
    wall_mask = cv2.erode(wall_mask, gap_kernel, iterations=1)

    wall_pixels = np.sum(wall_mask > 0)
    print(f"   Wall pixels detected: {wall_pixels}")

    # Save wall mask for inspection
    output_dir = Path(__file__).parent / "outputs"
    output_dir.mkdir(exist_ok=True)
    cv2.imwrite(str(output_dir / "semantic_wall_mask.png"), wall_mask)
    print(f"   Saved wall mask to: {output_dir / 'semantic_wall_mask.png'}")

    # Run wall extraction
    print("\n3. Running multi-method wall extraction pipeline...")
    scale_px_per_m = 100  # Default scale

    result = extract_walls(wall_mask, scale_px_per_m=scale_px_per_m)

    # Report results
    print("\n" + "=" * 80)
    print("EXTRACTION RESULTS")
    print("=" * 80)

    print(f"\n   Wall count:        {result.wall_count}")
    print(f"   Confidence:        {result.confidence:.4f}")
    print(f"   Method used:       {result.metadata.method_used}")
    print(f"   Ensemble used:     {result.metadata.ensemble_used}")
    print(f"   Processing time:   {result.metadata.processing_time_ms:.1f} ms")
    print(f"   Needs review:      {result.metadata.needs_manual_review}")

    print("\n" + "-" * 80)
    print("WINNING METHOD SCORE BREAKDOWN")
    print("-" * 80)
    if result.metadata.winning_score:
        score = result.metadata.winning_score
        print(f"   Coverage:          {score.coverage:.4f}  (weight: {score.WEIGHT_COVERAGE})")
        print(f"   Precision:         {score.precision:.4f}  (weight: {score.WEIGHT_PRECISION})")
        print(f"   Chamfer:           {score.chamfer:.4f}  (weight: {score.WEIGHT_CHAMFER})")
        print(f"   Connectivity:      {score.connectivity:.4f}  (weight: {score.WEIGHT_CONNECTIVITY})")
        print(f"   Sanity:            {score.sanity:.4f}  (weight: {score.WEIGHT_SANITY})")
        print(f"   Axis Alignment:    {score.axis_alignment:.4f}  (weight: {score.WEIGHT_AXIS_ALIGNMENT})")
        print(f"   ─────────────────────────────────────────")
        print(f"   TOTAL:             {score.total:.4f}")

    print("\n" + "-" * 80)
    print("ALL METHOD SCORES (DETAILED)")
    print("-" * 80)
    print(f"\n   {'Method':<12} {'Total':>8} {'Cover':>8} {'Prec':>8} {'Chamf':>8} {'Conn':>8} {'Sanity':>8} {'Axis':>8} {'Segs':>6}")
    print(f"   {'-'*12} {'-'*8} {'-'*8} {'-'*8} {'-'*8} {'-'*8} {'-'*8} {'-'*8} {'-'*6}")

    for method, score_obj in result.metadata.scores_by_method.items():
        count = result.metadata.method_segment_counts.get(method, 0)
        if hasattr(score_obj, 'total'):
            print(f"   {method:<12} {score_obj.total:>8.4f} {score_obj.coverage:>8.4f} {score_obj.precision:>8.4f} "
                  f"{score_obj.chamfer:>8.4f} {score_obj.connectivity:>8.4f} {score_obj.sanity:>8.4f} "
                  f"{score_obj.axis_alignment:>8.4f} {count:>6}")
        else:
            print(f"   {method:<12} {score_obj:>8.4f} {'N/A':>8} {'N/A':>8} {'N/A':>8} {'N/A':>8} {'N/A':>8} {'N/A':>8} {count:>6}")

    print("\n" + "-" * 80)
    print("METHOD RANKING (by total score)")
    print("-" * 80)

    # Sort methods by score
    sorted_methods = sorted(
        result.metadata.scores_by_method.items(),
        key=lambda x: x[1].total if hasattr(x[1], 'total') else 0,
        reverse=True
    )

    for rank, (method, score_obj) in enumerate(sorted_methods, 1):
        count = result.metadata.method_segment_counts.get(method, 0)
        total = score_obj.total if hasattr(score_obj, 'total') else 0
        winner = " ← WINNER" if method == result.metadata.method_used else ""
        print(f"   {rank}. {method:<12} score={total:.4f}  segments={count}{winner}")

    # Wall segment details
    print("\n" + "-" * 80)
    print("WALL SEGMENTS (first 15)")
    print("-" * 80)
    for i, seg in enumerate(result.segments[:15]):
        length = seg.length()
        angle = seg.angle_degrees()
        orient = "H" if seg.is_horizontal() else ("V" if seg.is_vertical() else "D")
        print(f"   {i+1:2d}. ({seg.p1.x:7.1f}, {seg.p1.y:7.1f}) → ({seg.p2.x:7.1f}, {seg.p2.y:7.1f})  "
              f"len={length:7.1f}px  angle={angle:6.1f}°  [{orient}]")

    if result.wall_count > 15:
        print(f"   ... and {result.wall_count - 15} more segments")

    # Create visualization
    print("\n4. Creating visualization...")
    vis_img = semantic_img.copy()

    # Draw extracted walls in green
    for seg in result.segments:
        pt1 = (int(seg.p1.x), int(seg.p1.y))
        pt2 = (int(seg.p2.x), int(seg.p2.y))
        cv2.line(vis_img, pt1, pt2, (0, 255, 0), 2)
        cv2.circle(vis_img, pt1, 4, (0, 200, 0), -1)
        cv2.circle(vis_img, pt2, 4, (0, 200, 0), -1)

    cv2.imwrite(str(output_dir / "semantic_extraction_result.png"), vis_img)
    print(f"   Saved to: {output_dir / 'semantic_extraction_result.png'}")

    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)

    return {
        "wall_count": result.wall_count,
        "confidence": result.confidence,
        "method": result.metadata.method_used,
        "scores": {
            method: score_obj.total if hasattr(score_obj, 'total') else 0
            for method, score_obj in result.metadata.scores_by_method.items()
        }
    }


if __name__ == "__main__":
    results = run_extraction_on_semantic_image()
