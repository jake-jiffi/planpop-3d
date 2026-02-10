'use client';

import { useTexture } from '@react-three/drei';
import { DoubleSide } from 'three';

interface FloorPlanOverlayProps {
  /** URL to the floor plan image */
  url: string;
  /** Floor plan width in pixels */
  pageWidth: number;
  /** Floor plan height in pixels */
  pageHeight: number;
  /** Scale value: mm per pixel */
  scaleValue: number;
}

/**
 * Renders the original floor plan image as a textured plane on the floor.
 * This helps users see how the 3D walls align with the original 2D plan.
 *
 * The plane is positioned so that its corner (0,0) aligns with the walls'
 * coordinate origin. Walls are generated at pixel coordinates converted to meters,
 * so the floor plan must be positioned the same way (not centered).
 *
 * Position is slightly above Y=0 so it's visible above the grid.
 */
export function FloorPlanOverlay({
  url,
  pageWidth,
  pageHeight,
  scaleValue,
}: FloorPlanOverlayProps): JSX.Element {
  const texture = useTexture(url);

  // Convert floor plan dimensions from pixels to meters
  // scaleValue is mm per pixel, divide by 1000 to get meters
  const widthM = (pageWidth * scaleValue) / 1000;
  const depthM = (pageHeight * scaleValue) / 1000;

  // Position slightly above floor to be visible above grid
  const yPosition = 0.01;

  // Position the plane so its corner is at origin, not its center
  // PlaneGeometry is centered by default, so we offset by half width/depth
  // Note: In floor plan space, Y increases downward, but in 3D, Z increases away
  // The floor plan's (0,0) is top-left, so we position accordingly
  const xOffset = widthM / 2;
  const zOffset = depthM / 2;

  return (
    <mesh
      position={[xOffset, yPosition, zOffset]}
      rotation={[-Math.PI / 2, 0, 0]}
    >
      <planeGeometry args={[widthM, depthM]} />
      <meshBasicMaterial
        map={texture}
        transparent
        opacity={0.85}
        side={DoubleSide}
        depthWrite={false}
      />
    </mesh>
  );
}
