"""
Integration test simulating Rydalmere floor plan extraction.

Creates a realistic multi-room semantic floor plan image and runs
the complete wall extraction pipeline.
"""

import numpy as np
import cv2
import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.wall_extraction import extract_walls
from app.services.gemini_preprocessor import extract_walls_from_semantic_image


def create_rydalmere_style_floor_plan(width: int = 800, height: int = 600) -> np.ndarray:
    """
    Create a semantic image simulating the Rydalmere floor plan structure.

    Colors (BGR format for OpenCV):
    - Red walls: (0, 0, 255)
    - Blue doors: (255, 0, 0)
    - Cyan windows: (255, 255, 0)
    - Yellow stairs: (0, 255, 255)
    - Magenta scale bar: (255, 0, 255)
    """
    # Create white background
    img = np.ones((height, width, 3), dtype=np.uint8) * 255

    # Wall color (red in BGR)
    wall_color = (0, 0, 255)
    wall_thickness = 12

    # Door color (blue in BGR)
    door_color = (255, 0, 0)

    # Window color (cyan in BGR)
    window_color = (255, 255, 0)

    # Define a multi-room layout similar to Rydalmere
    # Outer perimeter
    outer_left = 50
    outer_right = 750
    outer_top = 50
    outer_bottom = 550

    # Draw outer walls
    # Top wall
    cv2.rectangle(img, (outer_left, outer_top), (outer_right, outer_top + wall_thickness), wall_color, -1)
    # Bottom wall
    cv2.rectangle(img, (outer_left, outer_bottom - wall_thickness), (outer_right, outer_bottom), wall_color, -1)
    # Left wall
    cv2.rectangle(img, (outer_left, outer_top), (outer_left + wall_thickness, outer_bottom), wall_color, -1)
    # Right wall
    cv2.rectangle(img, (outer_right - wall_thickness, outer_top), (outer_right, outer_bottom), wall_color, -1)

    # Interior walls creating rooms
    # Vertical divider 1 (creating living room on left)
    v1_x = 300
    cv2.rectangle(img, (v1_x, outer_top), (v1_x + wall_thickness, 350), wall_color, -1)

    # Vertical divider 2 (creating kitchen/dining)
    v2_x = 500
    cv2.rectangle(img, (v2_x, 250), (v2_x + wall_thickness, outer_bottom), wall_color, -1)

    # Horizontal divider 1 (separating top rooms)
    h1_y = 250
    cv2.rectangle(img, (v1_x, h1_y), (outer_right, h1_y + wall_thickness), wall_color, -1)

    # Horizontal divider 2 (creating bottom corridor)
    h2_y = 400
    cv2.rectangle(img, (outer_left, h2_y), (v1_x + wall_thickness, h2_y + wall_thickness), wall_color, -1)

    # Small bathroom/laundry area
    cv2.rectangle(img, (150, h2_y), (150 + wall_thickness, outer_bottom), wall_color, -1)

    # Add doors (gaps in walls)
    # Door 1: Living room to hallway
    cv2.rectangle(img, (v1_x, 280), (v1_x + wall_thickness, 340), door_color, -1)

    # Door 2: Kitchen entry
    cv2.rectangle(img, (v2_x, 320), (v2_x + wall_thickness, 380), door_color, -1)

    # Door 3: Bathroom
    cv2.rectangle(img, (170, h2_y), (220, h2_y + wall_thickness), door_color, -1)

    # Door 4: Bedroom
    cv2.rectangle(img, (550, h1_y), (620, h1_y + wall_thickness), door_color, -1)

    # Front door
    cv2.rectangle(img, (350, outer_bottom - wall_thickness), (420, outer_bottom), door_color, -1)

    # Add windows
    # Window on left wall
    cv2.rectangle(img, (outer_left, 150), (outer_left + wall_thickness, 250), window_color, -1)

    # Window on right wall
    cv2.rectangle(img, (outer_right - wall_thickness, 100), (outer_right, 200), window_color, -1)

    # Window on top wall
    cv2.rectangle(img, (150, outer_top), (250, outer_top + wall_thickness), window_color, -1)
    cv2.rectangle(img, (550, outer_top), (650, outer_top + wall_thickness), window_color, -1)

    # Add scale bar (magenta)
    scale_color = (255, 0, 255)
    cv2.rectangle(img, (650, 570), (750, 580), scale_color, -1)
    cv2.putText(img, "5m", (680, 595), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)

    return img


def run_extraction_test():
    """Run extraction pipeline on synthetic Rydalmere floor plan."""
    print("=" * 70)
    print("RYDALMERE FLOOR PLAN EXTRACTION TEST")
    print("=" * 70)

    # Create synthetic floor plan
    print("\n1. Creating synthetic Rydalmere-style floor plan...")
    semantic_img = create_rydalmere_style_floor_plan(800, 600)
    print(f"   Image size: {semantic_img.shape}")

    # Save for inspection
    output_dir = Path(__file__).parent / "outputs"
    output_dir.mkdir(exist_ok=True)
    cv2.imwrite(str(output_dir / "rydalmere_synthetic.png"), semantic_img)
    print(f"   Saved to: {output_dir / 'rydalmere_synthetic.png'}")

    # Extract wall mask (red channel)
    print("\n2. Extracting wall mask from semantic image...")
    # Red walls: high red, low green, low blue
    # In BGR: low B, low G, high R
    red_mask = (
        (semantic_img[:, :, 2] > 200) &  # High R
        (semantic_img[:, :, 1] < 100) &  # Low G
        (semantic_img[:, :, 0] < 100)    # Low B
    )
    wall_mask = red_mask.astype(np.uint8) * 255

    wall_pixels = np.sum(wall_mask > 0)
    print(f"   Wall pixels detected: {wall_pixels}")
    cv2.imwrite(str(output_dir / "rydalmere_wall_mask.png"), wall_mask)

    # Run wall extraction
    print("\n3. Running multi-method wall extraction pipeline...")
    scale_px_per_m = 100  # 100 pixels = 1 meter

    result = extract_walls(wall_mask, scale_px_per_m=scale_px_per_m)

    # Report results
    print("\n" + "=" * 70)
    print("EXTRACTION RESULTS")
    print("=" * 70)

    print(f"\n   Wall count:        {result.wall_count}")
    print(f"   Confidence:        {result.confidence:.3f}")
    print(f"   Method used:       {result.metadata.method_used}")
    print(f"   Ensemble used:     {result.metadata.ensemble_used}")
    print(f"   Processing time:   {result.metadata.processing_time_ms:.1f} ms")
    print(f"   Needs review:      {result.metadata.needs_manual_review}")

    print("\n   Score Breakdown:")
    if result.metadata.winning_score:
        score = result.metadata.winning_score
        print(f"      Coverage:       {score.coverage:.3f} (weight: {score.WEIGHT_COVERAGE})")
        print(f"      Precision:      {score.precision:.3f} (weight: {score.WEIGHT_PRECISION})")
        print(f"      Chamfer:        {score.chamfer:.3f} (weight: {score.WEIGHT_CHAMFER})")
        print(f"      Connectivity:   {score.connectivity:.3f} (weight: {score.WEIGHT_CONNECTIVITY})")
        print(f"      Sanity:         {score.sanity:.3f} (weight: {score.WEIGHT_SANITY})")
        print(f"      Axis Alignment: {score.axis_alignment:.3f} (weight: {score.WEIGHT_AXIS_ALIGNMENT})")
        print(f"      ─────────────────────────────")
        print(f"      TOTAL:          {score.total:.3f}")

    print("\n   Scores by Method:")
    for method, score in result.metadata.scores_by_method.items():
        if hasattr(score, 'total'):
            print(f"      {method:12s}  score={score.total:.3f}")
        else:
            print(f"      {method:12s}  score={score:.3f}")

    print("\n   Segment Counts by Method:")
    for method, count in result.metadata.method_segment_counts.items():
        print(f"      {method:12s}  segments={count}")

    # Wall details
    print("\n   Wall Segments:")
    for i, seg in enumerate(result.segments[:10]):  # First 10 segments
        length = seg.length()
        angle = seg.angle_degrees()
        orient = "H" if seg.is_horizontal() else ("V" if seg.is_vertical() else "D")
        print(f"      {i+1:2d}. ({seg.p1.x:6.1f}, {seg.p1.y:6.1f}) → ({seg.p2.x:6.1f}, {seg.p2.y:6.1f})  "
              f"len={length:6.1f}px  angle={angle:5.1f}°  [{orient}]")

    if result.wall_count > 10:
        print(f"      ... and {result.wall_count - 10} more segments")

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

    cv2.imwrite(str(output_dir / "rydalmere_extraction_result.png"), vis_img)
    print(f"   Saved to: {output_dir / 'rydalmere_extraction_result.png'}")

    # Test the full Gemini preprocessor pipeline
    print("\n5. Testing full extract_walls_from_semantic_image pipeline...")
    walls = extract_walls_from_semantic_image(
        semantic_img,
        scale_px_per_m=100
    )

    print(f"\n   Walls from Gemini preprocessor: {len(walls)}")
    for i, wall in enumerate(walls[:5]):
        print(f"      {i+1}. {wall}")
    if len(walls) > 5:
        print(f"      ... and {len(walls) - 5} more walls")

    print("\n" + "=" * 70)
    print("TEST COMPLETE")
    print("=" * 70)

    # Return summary for assertions
    return {
        "wall_count": result.wall_count,
        "confidence": result.confidence,
        "method": result.metadata.method_used,
        "coverage": result.metadata.winning_score.coverage if result.metadata.winning_score else 0,
        "precision": result.metadata.winning_score.precision if result.metadata.winning_score else 0,
    }


if __name__ == "__main__":
    results = run_extraction_test()

    # Basic assertions
    print("\n\nValidation Checks:")

    # Should extract at least 8 wall segments (outer walls + major interior walls)
    if results["wall_count"] >= 8:
        print("✓ Wall count >= 8")
    else:
        print(f"✗ Wall count only {results['wall_count']}, expected >= 8")

    # Confidence should be reasonable
    if results["confidence"] >= 0.4:
        print(f"✓ Confidence {results['confidence']:.3f} >= 0.4")
    else:
        print(f"✗ Confidence {results['confidence']:.3f} < 0.4")

    # Coverage should be decent
    if results["coverage"] >= 0.5:
        print(f"✓ Coverage {results['coverage']:.3f} >= 0.5")
    else:
        print(f"✗ Coverage {results['coverage']:.3f} < 0.5")

    # Precision should be high (walls are well-defined)
    if results["precision"] >= 0.7:
        print(f"✓ Precision {results['precision']:.3f} >= 0.7")
    else:
        print(f"✗ Precision {results['precision']:.3f} < 0.7")
