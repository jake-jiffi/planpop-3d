'use client';

import { Suspense, useState, useRef, useCallback, useEffect } from 'react';
import { Canvas } from '@react-three/fiber';
import { Model } from './Model';
import { FloorPlanOverlay } from './FloorPlanOverlay';
import { Controls } from './Controls';
import { LayerPanel } from './LayerPanel';
import { useLayerVisibility } from './useLayerVisibility';
import { cn } from '@/lib/utils';

type ControlMode = 'orbit' | 'walk';

interface SceneProps {
  modelUrl: string;
  /** URL to the original floor plan image for overlay */
  floorPlanUrl?: string;
  /** Floor plan width in pixels (required for overlay) */
  pageWidth?: number;
  /** Floor plan height in pixels (required for overlay) */
  pageHeight?: number;
  /** Scale value in mm per pixel (required for overlay) */
  scaleValue?: number;
  /** Initial ceiling visibility state */
  initialShowCeiling?: boolean;
  className?: string;
}

function LoadingFallback(): JSX.Element {
  return (
    <mesh>
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial color="#94a3b8" wireframe />
    </mesh>
  );
}

function SceneLights(): JSX.Element {
  return (
    <>
      {/* Light blue sky background */}
      <color attach="background" args={['#b3d9ff']} />

      {/* Strong ambient light for overall visibility (works through ceiling) */}
      <ambientLight intensity={1.8} />

      {/* Hemisphere light for natural sky/ground lighting */}
      <hemisphereLight
        args={['#ffffff', '#f0f0f0', 1.0]}
        position={[0, 50, 0]}
      />

      {/* Main directional light (sun) */}
      <directionalLight
        position={[20, 40, 20]}
        intensity={1.5}
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
      />

      {/* Fill lights from multiple angles for interior illumination */}
      <directionalLight position={[-20, 30, -20]} intensity={1.0} />
      <directionalLight position={[0, 20, -30]} intensity={0.8} />
      <directionalLight position={[30, 10, 0]} intensity={0.6} />
      <directionalLight position={[-30, 10, 0]} intensity={0.6} />

      {/* Interior point lights for when ceiling is on */}
      <pointLight position={[0, 2, 0]} intensity={50} distance={20} decay={2} />
      <pointLight position={[10, 2, 10]} intensity={40} distance={15} decay={2} />
      <pointLight position={[-10, 2, 10]} intensity={40} distance={15} decay={2} />
      <pointLight position={[10, 2, -10]} intensity={40} distance={15} decay={2} />
      <pointLight position={[-10, 2, -10]} intensity={40} distance={15} decay={2} />
    </>
  );
}

export function Scene({
  modelUrl,
  floorPlanUrl,
  pageWidth,
  pageHeight,
  scaleValue,
  initialShowCeiling = false, // Default to hidden - ceiling is managed in layers
  className,
}: SceneProps): JSX.Element {
  const [mode, setMode] = useState<ControlMode>('orbit');
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [realismMode, setRealismMode] = useState(true);
  const [layerPanelOpen, setLayerPanelOpen] = useState(false);
  const [isPointerLocked, setIsPointerLocked] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const lastEscapeTime = useRef<number>(0);

  // Layer visibility management
  const {
    visibility,
    toggleItem,
    toggleGroup,
    showAll,
    hideAll,
    getGroupState,
    groups,
    setMeshNames,
  } = useLayerVisibility(initialShowCeiling);

  // Handle pointer lock state changes
  const handlePointerLockChange = useCallback((isLocked: boolean) => {
    setIsPointerLocked(isLocked);
  }, []);

  // Check if we have all the data needed to render the floor plan overlay
  const canShowFloorPlan = Boolean(
    floorPlanUrl && pageWidth && pageHeight && scaleValue
  );

  const toggleFullscreen = useCallback(async () => {
    if (!containerRef.current) return;

    try {
      if (!document.fullscreenElement) {
        await containerRef.current.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch (err) {
      console.error('Fullscreen error:', err);
    }
  }, []);

  useEffect(() => {
    const handleFullscreenChange = (): void => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };

    // Handle double-escape for fullscreen exit in walk mode
    const handleKeyDown = (e: KeyboardEvent): void => {
      if (e.code === 'Escape' && isFullscreen && !isPointerLocked) {
        const now = Date.now();
        // If second escape within 500ms, exit fullscreen
        if (now - lastEscapeTime.current < 500) {
          document.exitFullscreen().catch(() => {});
        }
        lastEscapeTime.current = now;
      }
    };

    document.addEventListener('fullscreenchange', handleFullscreenChange);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('fullscreenchange', handleFullscreenChange);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isFullscreen, isPointerLocked]);

  // Handle mesh names loaded from model
  const handleMeshNamesLoaded = useCallback(
    (names: string[]) => {
      setMeshNames(names);
    },
    [setMeshNames]
  );

  return (
    <div ref={containerRef} className={cn('relative h-full w-full', className)}>
      {/* Mode toggle overlay - left */}
      <div className="absolute left-3 top-3 z-10 flex gap-1 rounded-lg bg-black/60 p-1 backdrop-blur-sm">
        <button
          type="button"
          onClick={() => setMode('orbit')}
          className={cn(
            'rounded px-3.5 py-1.5 text-[13px] font-medium transition-all duration-150 border-none cursor-pointer',
            mode === 'orbit'
              ? 'bg-[var(--primary)] text-white'
              : 'text-slate-400 hover:text-white bg-transparent'
          )}
        >
          Orbit
        </button>
        <button
          type="button"
          onClick={() => setMode('walk')}
          className={cn(
            'rounded px-3.5 py-1.5 text-[13px] font-medium transition-all duration-150 border-none cursor-pointer',
            mode === 'walk'
              ? 'bg-[var(--primary)] text-white'
              : 'text-slate-400 hover:text-white bg-transparent'
          )}
        >
          Walk
        </button>
      </div>

      {/* Right side controls - realism, fullscreen, layers */}
      {/* Hide controls when pointer is locked in walk mode */}
      <div className={cn(
        "absolute right-3 top-3 z-10 flex gap-2 items-start transition-opacity duration-200",
        isPointerLocked && "opacity-0 pointer-events-none"
      )}>
        {/* Realism mode toggle (only show in walk mode) */}
        {mode === 'walk' && (
          <button
            type="button"
            onClick={() => setRealismMode((prev) => !prev)}
            className={cn(
              'flex items-center gap-2 rounded-lg px-3 py-1.5 text-[13px] font-medium transition-all duration-150 border-none cursor-pointer backdrop-blur-sm',
              realismMode
                ? 'bg-[var(--primary)] text-white'
                : 'bg-black/60 text-slate-300 hover:text-white'
            )}
            title={realismMode ? 'Disable realism (head bob, momentum)' : 'Enable realism (head bob, momentum)'}
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <circle cx="12" cy="12" r="10" />
              <path d="M12 6v6l4 2" />
            </svg>
            Realism
          </button>
        )}

        {/* Fullscreen toggle */}
        <button
          type="button"
          onClick={toggleFullscreen}
          className="flex items-center justify-center rounded-lg bg-black/60 p-2 text-slate-300 hover:text-white transition-all duration-150 border-none cursor-pointer backdrop-blur-sm"
          title={isFullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}
        >
          {isFullscreen ? (
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M8 3v3a2 2 0 0 1-2 2H3" />
              <path d="M21 8h-3a2 2 0 0 1-2-2V3" />
              <path d="M3 16h3a2 2 0 0 1 2 2v3" />
              <path d="M16 21v-3a2 2 0 0 1 2-2h3" />
            </svg>
          ) : (
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M8 3H5a2 2 0 0 0-2 2v3" />
              <path d="M21 8V5a2 2 0 0 0-2-2h-3" />
              <path d="M3 16v3a2 2 0 0 0 2 2h3" />
              <path d="M16 21h3a2 2 0 0 0 2-2v-3" />
            </svg>
          )}
        </button>

        {/* Layer panel */}
        <LayerPanel
          groups={groups}
          visibility={visibility}
          onToggleItem={toggleItem}
          onToggleGroup={toggleGroup}
          getGroupState={getGroupState}
          onShowAll={showAll}
          onHideAll={hideAll}
          isOpen={layerPanelOpen}
          onToggle={() => setLayerPanelOpen(!layerPanelOpen)}
        />
      </div>

      {/* Mode instructions */}
      {mode === 'walk' ? (
        <div className="absolute bottom-3 left-1/2 z-10 -translate-x-1/2 rounded-lg bg-black/60 px-4 py-1.5 text-xs text-slate-200 whitespace-nowrap backdrop-blur-sm">
          {isPointerLocked
            ? 'WASD to move. Shift = run. Space = jump. Esc to release mouse.'
            : 'Click to look around. WASD to move. Shift = run. Space = jump.'}
        </div>
      ) : (
        <div className="absolute bottom-3 left-1/2 z-10 -translate-x-1/2 rounded-lg bg-black/60 px-4 py-1.5 text-xs text-slate-200 whitespace-nowrap backdrop-blur-sm">
          Drag to rotate. Scroll to zoom. WASD to move. Shift = fast.
        </div>
      )}


      <Canvas
        camera={{ position: [25, 30, 25], fov: 50, near: 0.1, far: 1000 }}
        style={{ width: '100%', height: '100%' }}
        gl={{ antialias: true }}
        shadows
      >
        <SceneLights />
        <gridHelper args={[50, 50, '#64748b', '#334155']} />

        <Suspense fallback={<LoadingFallback />}>
          <Model
            url={modelUrl}
            visibility={visibility}
            onMeshNamesLoaded={handleMeshNamesLoaded}
          />
          {canShowFloorPlan && (
            <FloorPlanOverlay
              url={floorPlanUrl!}
              pageWidth={pageWidth!}
              pageHeight={pageHeight!}
              scaleValue={scaleValue!}
            />
          )}
        </Suspense>

        <Controls
          mode={mode}
          realismMode={realismMode}
          onPointerLockChange={handlePointerLockChange}
        />
      </Canvas>
    </div>
  );
}
