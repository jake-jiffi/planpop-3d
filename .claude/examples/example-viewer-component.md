# Example: 3D Viewer Component - PlanPop 3D

Interactive 3D viewer component for displaying floor plan models using React Three Fiber.

## File location

`apps/web/components/3d-viewer/model-viewer.tsx`

## Implementation

```typescript
'use client';

import { useEffect, useRef, useState } from 'react';
import { Canvas, useFrame, useLoader } from '@react-three/fiber';
import { OrbitControls, Grid, PerspectiveCamera, Html } from '@react-three/drei';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader';
import * as THREE from 'three';
import { AlertCircle, RotateCw, Maximize2 } from 'lucide-react';

interface ModelViewerProps {
  modelUrl: string;
  projectName?: string;
  onError?: (error: Error) => void;
}

/**
 * Main 3D Viewer Component
 *
 * Features:
 * - Load and display GLB models
 * - Orbit camera controls for inspection
 * - Grid reference plane
 * - Lighting setup for white-card visualization
 * - Loading states and error handling
 * - Responsive sizing
 */
export function ModelViewer({
  modelUrl,
  projectName = 'Floor Plan',
  onError,
}: ModelViewerProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const canvasRef = useRef<HTMLDivElement>(null);

  const handleError = (err: Error) => {
    const message = getErrorMessage(err);
    setError(message);
    console.error('Viewer error', { error: err.message, modelUrl });

    if (onError) {
      onError(err);
    }
  };

  return (
    <div
      ref={canvasRef}
      className="w-full h-full bg-viewer-background overflow-hidden relative"
    >
      {error && (
        <ViewerError
          message={error}
          onRetry={() => {
            setError(null);
            setIsLoading(true);
          }}
        />
      )}

      {isLoading && <ViewerLoading projectName={projectName} />}

      <ErrorBoundary onError={handleError}>
        <Canvas
          camera={{
            position: [8, 6, 8],
            fov: 50,
            near: 0.1,
            far: 10000,
          }}
          style={{
            width: '100%',
            height: '100%',
            display: error ? 'none' : 'block',
          }}
        >
          <PerspectiveCamera makeDefault />

          {/* Lighting */}
          <ambientLight intensity={0.6} color="#ffffff" />
          <directionalLight
            position={[10, 15, 10]}
            intensity={0.8}
            color="#ffffff"
            castShadow
            shadow-mapSize-width={2048}
            shadow-mapSize-height={2048}
          />

          {/* Grid floor reference */}
          <Grid
            args={[20, 20]}
            cellSize={0.5}
            cellColor="#a0a0a0"
            sectionSize={5}
            sectionColor="#404040"
            fadeStrength={1}
            fadeDistance={100}
            fadeFrom={100}
          />

          {/* Model loading and display */}
          <ModelLoader
            modelUrl={modelUrl}
            onLoadStart={() => setIsLoading(true)}
            onLoadEnd={() => setIsLoading(false)}
            onError={handleError}
          />

          {/* Camera controls */}
          <OrbitControls
            autoRotate={false}
            autoRotateSpeed={2}
            enableDamping
            dampingFactor={0.05}
            enableZoom
            zoomSpeed={1}
            minDistance={2}
            maxDistance={100}
            enablePan
            panSpeed={1}
          />

          {/* Environment */}
          <color attach="background" args={['#f8fafc']} />
        </Canvas>
      </ErrorBoundary>

      {/* Viewer controls overlay */}
      <ViewerControls modelUrl={modelUrl} />
    </div>
  );
}

/**
 * Model loader component
 * Handles GLB file loading and mesh setup
 */
interface ModelLoaderProps {
  modelUrl: string;
  onLoadStart: () => void;
  onLoadEnd: () => void;
  onError: (error: Error) => void;
}

function ModelLoader({
  modelUrl,
  onLoadStart,
  onLoadEnd,
  onError,
}: ModelLoaderProps) {
  const groupRef = useRef<THREE.Group>(null);
  const [gltf, setGltf] = useState<any>(null);

  useEffect(() => {
    onLoadStart();

    const loader = new GLTFLoader();

    loader.load(
      modelUrl,
      (loadedGltf) => {
        // Model loaded successfully
        const scene = loadedGltf.scene;

        // Optimize materials for white-card appearance
        scene.traverse((child) => {
          if (child instanceof THREE.Mesh) {
            // Use simple white material
            child.material = new THREE.MeshPhongMaterial({
              color: 0xffffff,
              shininess: 10,
              flatShading: false,
            });

            // Enable shadows
            child.castShadow = true;
            child.receiveShadow = true;
          }
        });

        setGltf(loadedGltf);
        onLoadEnd();

        console.log('Model loaded', {
          url: modelUrl,
          meshes: countMeshes(scene),
          vertices: countVertices(scene),
        });
      },
      (progress) => {
        // Handle loading progress
        const percentComplete = (progress.loaded / progress.total) * 100;
        console.debug('Model loading', { percentComplete });
      },
      (err) => {
        // Handle errors
        const error = new Error(
          `Failed to load model: ${err.message || 'Unknown error'}`
        );
        onError(error);
        onLoadEnd();
      }
    );
  }, [modelUrl, onLoadStart, onLoadEnd, onError]);

  if (!gltf) {
    return null;
  }

  return <primitive ref={groupRef} object={gltf.scene} />;
}

/**
 * Viewer controls overlay
 * Download and display mode buttons
 */
interface ViewerControlsProps {
  modelUrl: string;
}

function ViewerControls({ modelUrl }: ViewerControlsProps) {
  const handleDownload = async () => {
    try {
      // Download GLB file
      const response = await fetch(modelUrl);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'floor-plan-model.glb';
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Download failed', error);
      alert('Failed to download model');
    }
  };

  const handleFullscreen = () => {
    const container = document.querySelector('.model-viewer-container');
    if (container?.requestFullscreen) {
      container.requestFullscreen().catch((err) => {
        console.error('Fullscreen failed', err);
      });
    }
  };

  return (
    <div className="absolute bottom-4 right-4 flex gap-2 z-10">
      <button
        onClick={handleDownload}
        className="bg-primary text-primary-foreground rounded-lg p-3 hover:bg-primary-hover shadow-lg transition"
        title="Download model"
        aria-label="Download model"
      >
        <svg
          className="w-5 h-5"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
          />
        </svg>
      </button>

      <button
        onClick={handleFullscreen}
        className="bg-primary text-primary-foreground rounded-lg p-3 hover:bg-primary-hover shadow-lg transition"
        title="Fullscreen"
        aria-label="Toggle fullscreen"
      >
        <Maximize2 className="w-5 h-5" />
      </button>
    </div>
  );
}

/**
 * Loading spinner component
 */
interface ViewerLoadingProps {
  projectName: string;
}

function ViewerLoading({ projectName }: ViewerLoadingProps) {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center bg-white bg-opacity-95 z-20">
      <div className="text-center">
        <div className="mb-4 flex justify-center">
          <div className="relative w-12 h-12">
            <div className="absolute inset-0 rounded-full border-4 border-muted border-t-primary animate-spin"></div>
          </div>
        </div>
        <p className="text-lg font-semibold text-foreground">
          Generating 3D view...
        </p>
        <p className="text-sm text-muted-foreground mt-2">{projectName}</p>
        <p className="text-xs text-muted-foreground mt-4">
          This may take up to 30 seconds
        </p>
      </div>
    </div>
  );
}

/**
 * Error display component
 */
interface ViewerErrorProps {
  message: string;
  onRetry: () => void;
}

function ViewerError({ message, onRetry }: ViewerErrorProps) {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center bg-white z-20">
      <div className="text-center max-w-sm">
        <div className="mb-4 flex justify-center">
          <AlertCircle className="w-12 h-12 text-destructive" />
        </div>
        <h3 className="text-lg font-semibold text-foreground mb-2">
          Unable to load model
        </h3>
        <p className="text-sm text-muted-foreground mb-6">{message}</p>
        <div className="flex gap-2">
          <button
            onClick={onRetry}
            className="flex-1 bg-primary text-primary-foreground rounded-lg px-4 py-2 hover:bg-primary-hover transition flex items-center justify-center gap-2"
          >
            <RotateCw className="w-4 h-4" />
            Try again
          </button>
          <a
            href="/dashboard"
            className="flex-1 bg-muted text-foreground rounded-lg px-4 py-2 hover:bg-muted-foreground transition text-center"
          >
            Back to projects
          </a>
        </div>
      </div>
    </div>
  );
}

/**
 * Error boundary for catching Three.js errors
 */
interface ErrorBoundaryProps {
  children: React.ReactNode;
  onError: (error: Error) => void;
}

class ErrorBoundary extends React.Component<
  ErrorBoundaryProps,
  { hasError: boolean }
> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error: Error) {
    this.props.onError(error);
  }

  render() {
    if (this.state.hasError) {
      return null; // Error handled by parent component
    }

    return this.props.children;
  }
}

/**
 * Helper: Get user-friendly error message
 */
function getErrorMessage(error: Error): string {
  const message = error.message.toLowerCase();

  if (message.includes('404') || message.includes('not found')) {
    return 'Model file not found. It may have been deleted.';
  }

  if (message.includes('cors')) {
    return 'Unable to access model file. Try downloading instead.';
  }

  if (message.includes('timeout')) {
    return 'Model took too long to load. Please refresh the page.';
  }

  if (message.includes('webgl')) {
    return 'Your browser does not support 3D viewing. Please download the model file.';
  }

  if (message.includes('memory')) {
    return 'Model too large for browser. Please download the file instead.';
  }

  return 'Failed to load 3D model. Please try again.';
}

/**
 * Helper: Count meshes in scene
 */
function countMeshes(scene: THREE.Scene): number {
  let count = 0;
  scene.traverse((child) => {
    if (child instanceof THREE.Mesh) count++;
  });
  return count;
}

/**
 * Helper: Count vertices in scene
 */
function countVertices(scene: THREE.Scene): number {
  let count = 0;
  scene.traverse((child) => {
    if (child instanceof THREE.Mesh) {
      const geometry = child.geometry;
      if (geometry.index) {
        count += geometry.index.count;
      } else if (geometry.attributes.position) {
        count += geometry.attributes.position.count;
      }
    }
  });
  return count;
}
```

## Usage in page

```typescript
// app/(auth)/project/[id]/page.tsx
import { ModelViewer } from '@/components/3d-viewer/model-viewer';

export default async function ProjectPage({ params }: { params: { id: string } }) {
  const session = await getSession();
  const project = await getProject(params.id, session.userId);

  if (!project) {
    notFound();
  }

  if (project.status === 'processing') {
    return <ConversionInProgress />;
  }

  if (project.status === 'failed') {
    return <ConversionFailed error={project.errorMessage} />;
  }

  if (project.status === 'needs_scale') {
    return <ScaleInputForm projectId={project.id} />;
  }

  // Show viewer for completed projects
  return (
    <div className="h-screen flex flex-col">
      <div className="flex-1 model-viewer-container">
        <ModelViewer
          modelUrl={getSignedUrl(project.outputGlbPath)}
          projectName={project.name}
          onError={(error) => {
            console.error('Viewer error:', error);
            // Could show error toast here
          }}
        />
      </div>
    </div>
  );
}
```

## Performance considerations

### Large models

- GLB files >100MB may fail in browser
- Use simplified versions for preview
- Offer download for full quality

### Mobile devices

- Reduce shadow quality on mobile
- Limit mesh complexity
- Implement touch gesture controls

### Browser compatibility

- Chrome, Firefox, Safari, Edge: Full support
- IE 11: No WebGL support
- Mobile Chrome: Good but slower

## Optimization tips

1. **Simplify meshes** - Use lower polygon count for large models
2. **Use GLB format** - Binary format, smaller than OBJ
3. **Lazy load** - Don't render until user opens viewer
4. **Cache models** - Browser HTTP cache for multiple views
5. **Progressive loading** - Show low-detail first, then upgrade

## Accessibility

- Keyboard navigation with arrow keys
- Touch gestures on mobile
- Focus management for controls
- Alt text for error states
- High contrast for UI elements

