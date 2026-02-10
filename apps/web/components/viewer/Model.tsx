'use client';

import { useEffect, useRef } from 'react';
import { useGLTF } from '@react-three/drei';
import type { Group, Mesh } from 'three';

interface ModelProps {
  url: string;
  /** Legacy: toggle ceiling visibility (used if visibility prop not provided) */
  showCeiling?: boolean;
  /** Per-mesh visibility state */
  visibility?: Record<string, boolean>;
  /** Callback when mesh names are extracted from the model */
  onMeshNamesLoaded?: (names: string[]) => void;
}

export function Model({
  url,
  showCeiling = true,
  visibility,
  onMeshNamesLoaded,
}: ModelProps): JSX.Element {
  const { scene } = useGLTF(url);
  const groupRef = useRef<Group>(null);
  const hasExtractedNames = useRef(false);

  useEffect(() => {
    // Dispose of the cached GLTF when the component unmounts or the URL changes
    return () => {
      useGLTF.preload(url);
    };
  }, [url]);

  // Extract mesh names once when scene loads
  useEffect(() => {
    if (hasExtractedNames.current || !onMeshNamesLoaded) return;

    const meshNames: string[] = [];
    scene.traverse((child) => {
      if ((child as Mesh).isMesh && child.name) {
        meshNames.push(child.name);
      }
    });

    if (meshNames.length > 0) {
      hasExtractedNames.current = true;
      onMeshNamesLoaded(meshNames);
    }
  }, [scene, onMeshNamesLoaded]);

  // Apply visibility from visibility prop (or fall back to showCeiling for backward compatibility)
  useEffect(() => {
    scene.traverse((child) => {
      if ((child as Mesh).isMesh) {
        const name = child.name;
        const nameLower = name.toLowerCase();

        // If visibility prop is provided and has this mesh, use it
        if (visibility && name in visibility) {
          child.visible = visibility[name];
        } else if (visibility && nameLower in visibility) {
          // Also check lowercase version
          child.visible = visibility[nameLower];
        } else {
          // Fall back to legacy showCeiling behavior
          if (nameLower.includes('ceiling') || nameLower.includes('roof') || nameLower.includes('top')) {
            child.visible = showCeiling;
          } else {
            child.visible = true;
          }
        }
      }
    });
  }, [scene, showCeiling, visibility]);

  // Don't use <Center> - walls and floor plan overlay must use same coordinate system
  // Both are positioned based on pixel coordinates converted to meters via scaleValue
  return (
    <group ref={groupRef}>
      <primitive object={scene} />
    </group>
  );
}
