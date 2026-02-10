# Code Style Guide

## TypeScript conventions

### Strict mode

- Enable `strict: true` in tsconfig.json
- Never use `any` - use `unknown` and type guards instead
- All functions must have explicit return types
- All parameters must be typed
- No `@ts-ignore` without documented reason in comment

### Naming conventions

| Type | Convention | Example |
|------|------------|---------|
| Variables | camelCase | `floorPlanFile`, `isProcessing`, `wallHeightMm` |
| Functions | camelCase | `parseFloorPlan`, `generateMeshGeometry`, `validateScale` |
| Types/Interfaces | PascalCase | `FloorPlan`, `ConversionResult`, `WallSegment` |
| Constants | SCREAMING_SNAKE | `MAX_FILE_SIZE_MB`, `WALL_HEIGHT_DEFAULT_MM` |
| Files (components) | PascalCase | `ModelViewer.tsx`, `UploadDropZone.tsx` |
| Files (utilities) | kebab-case | `calculate-scale.ts`, `parse-pdf.ts` |
| Directories | kebab-case | `3d-viewer/`, `floor-plan-processor/` |

### Import order

1. External packages (react, next, three)
2. Internal aliases (@/lib, @/components)
3. Relative imports (./utils)
4. Type imports (import type)

```typescript
import { useState, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { Canvas } from '@react-three/fiber';

import { ModelViewer } from '@/components/3d-viewer/model-viewer';
import { parseFloorPlan } from '@/lib/services/floor-plan-processor';
import { createProject } from '@/lib/db/projects';

import { useViewerControls } from './use-viewer-controls';

import type { FloorPlan, ConversionResult } from '@/types';
```

### Error handling

```typescript
// Good - explicit error handling with context
try {
  const mesh = await generateMeshFromFloorPlan(file);
  return { success: true, data: mesh };
} catch (error) {
  console.error('Floor plan conversion failed', {
    error,
    fileName: file.name,
    fileSize: file.size
  });
  return {
    success: false,
    error: 'Failed to generate 3D model. Please check your floor plan format.'
  };
}

// Good - typed error handling for known errors
try {
  const result = await convertFloorPlan(projectId);
} catch (error) {
  if (error instanceof ValidationError) {
    return { success: false, error: error.message, code: 'VALIDATION_FAILED' };
  }
  if (error instanceof ProcessingError) {
    return { success: false, error: 'Processing failed', code: 'PROCESSING_FAILED' };
  }
  throw error;
}

// Bad - swallowing errors silently
try {
  await processFile();
} catch {
  // Silent failure - user never knows what happened
}
```

## Folder structure (monorepo)

### Web app (`apps/web/`)

```
apps/web/
├── app/                        # Next.js 14+ App Router
│   ├── (public)/              # Public routes (no auth required)
│   │   ├── page.tsx           # Landing page
│   │   ├── pricing/           # Pricing page
│   │   └── about/             # About page
│   ├── (auth)/                # Authenticated routes only
│   │   ├── dashboard/         # User projects list
│   │   └── project/[id]/      # Project detail + viewer
│   ├── api/                   # API routes
│   │   ├── upload/route.ts    # POST file upload
│   │   ├── convert/route.ts   # POST trigger conversion
│   │   ├── export/route.ts    # POST prepare download
│   │   ├── webhook/           # External webhooks
│   │   │   └── stripe/route.ts
│   │   └── auth/              # Auth endpoints
│   └── layout.tsx             # Root layout with providers
├── components/
│   ├── ui/                    # Reusable primitives (Button, Input, Modal)
│   ├── 3d-viewer/            # 3D viewer components
│   │   ├── model-viewer.tsx
│   │   ├── viewer-controls.tsx
│   │   └── model-loader.tsx
│   ├── upload/               # Upload flow
│   │   ├── upload-dropzone.tsx
│   │   └── file-validator.tsx
│   ├── project/              # Project-related components
│   │   ├── project-header.tsx
│   │   └── download-controls.tsx
│   └── layout/               # Layout components
│       ├── header.tsx
│       └── sidebar.tsx
├── lib/
│   ├── db/                   # Database clients & queries
│   │   ├── client.ts         # Drizzle client
│   │   ├── queries.ts        # Reusable queries
│   │   └── schema.ts         # Drizzle schema (in drizzle/ dir)
│   ├── auth/                 # Authentication
│   │   ├── server.ts         # Server-side auth (getSession, getUserId)
│   │   └── client.ts         # Client-side auth (useAuth hook)
│   ├── services/             # Business logic
│   │   ├── project-service.ts
│   │   ├── file-upload.ts
│   │   └── conversion-service.ts
│   ├── providers/            # External API clients
│   │   ├── stripe.ts
│   │   ├── inngest.ts
│   │   └── supabase.ts
│   ├── validation/           # Zod schemas
│   │   ├── floor-plan.ts
│   │   ├── project.ts
│   │   └── payment.ts
│   └── utils/
│       ├── format.ts         # Formatting (bytes, dimensions)
│       └── calculations.ts   # Scale, geometry math
├── types/                    # Shared TypeScript types
│   ├── index.ts              # Export all types
│   ├── floor-plan.ts
│   ├── project.ts
│   └── viewer.ts
└── tests/                    # Test utilities & fixtures
    ├── fixtures/             # Mock data
    │   └── floor-plans.ts
    └── setup.ts
```

### Python processor (`services/processor/`)

```
services/processor/
├── main.py                      # FastAPI app entry point
├── routes/
│   ├── health.py               # Health check endpoint
│   └── process.py              # POST /process endpoint
├── processing/
│   ├── __init__.py
│   ├── floor_plan_parser.py    # PDF/image parsing (PyMuPDF, OpenCV)
│   ├── geometry_detector.py    # Wall detection & line extraction
│   ├── mesh_generator.py       # 3D mesh generation (trimesh)
│   └── validators.py           # Input validation
├── utils/
│   ├── config.py               # Configuration
│   └── logging.py              # Structured logging
├── tests/
│   ├── test_parser.py
│   ├── test_geometry.py
│   └── fixtures/
│       └── sample_floor_plans/ # Test PDFs/images
└── requirements.txt
```

### Inngest functions

```
inngest/functions/
├── index.ts                     # Function registry
├── floor-plan-conversion.ts     # Main conversion job
└── cleanup.ts                  # File cleanup after expiry
```

## Component patterns

### Server components (default for data fetching)

```typescript
// app/(auth)/project/[id]/page.tsx
// Fetch project data server-side, minimal client interactivity
import { ProjectViewer } from '@/components/project/project-viewer';

export default async function ProjectPage({ params }: { params: { id: string } }) {
  const session = await getSession();
  const project = await db.query.projects.findFirst({
    where: and(eq(projects.id, params.id), eq(projects.userId, session.userId)),
  });

  if (!project) {
    notFound();
  }

  return <ProjectViewer project={project} />;
}
```

### Client components (for interactive 3D viewer and forms)

```typescript
'use client';

import { Canvas } from '@react-three/fiber';
import { Model } from './model';

// Client component - manages 3D viewer state, interactions
export function ModelViewer({ modelUrl }: { modelUrl: string }) {
  const [rotationMode, setRotationMode] = useState<'orbit' | 'walk'>('orbit');

  return (
    <div className="w-full h-screen">
      <Canvas>
        <Model url={modelUrl} />
      </Canvas>
      <ViewerControls
        mode={rotationMode}
        onModeChange={setRotationMode}
      />
    </div>
  );
}
```

### Form/input components with proper validation

```typescript
'use client';

import { useState } from 'react';
import { createProject } from '@/app/api/projects/actions';
import { projectSchema } from '@/lib/validation/project';

export function CreateProjectForm() {
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(formData: FormData) {
    setIsSubmitting(true);
    setErrors({});

    const parsed = projectSchema.safeParse({
      name: formData.get('name'),
      wallHeightMm: parseInt(formData.get('wallHeightMm') || '2400'),
    });

    if (!parsed.success) {
      const fieldErrors = parsed.error.flatten().fieldErrors;
      setErrors(Object.fromEntries(
        Object.entries(fieldErrors).map(([k, v]) => [k, v?.[0] ?? 'Error'])
      ));
      setIsSubmitting(false);
      return;
    }

    try {
      const result = await createProject(parsed.data);
      if (result.success) {
        router.push(`/project/${result.projectId}`);
      } else {
        setErrors({ submit: result.error });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return <form action={handleSubmit}>...</form>;
}
```

## API route patterns for PlanPop 3D

### File upload route

```typescript
// app/api/upload/route.ts
import { NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';
import { getSession } from '@/lib/auth/server';
import { uploadFileToStorage, validateFile } from '@/lib/services/file-upload';

const uploadSchema = z.object({
  projectId: z.string().uuid(),
  fileName: z.string().min(1).max(255),
});

export async function POST(req: NextRequest) {
  // 1. Auth check
  const session = await getSession();
  if (!session?.user.id) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  // 2. Parse request
  const formData = await req.formData();
  const file = formData.get('file') as File;
  const projectId = formData.get('projectId') as string;

  // 3. Validate file
  const validation = await validateFile(file);
  if (!validation.success) {
    return NextResponse.json(
      { error: validation.error },
      { status: 400 }
    );
  }

  // 4. Upload to storage
  try {
    const filePath = await uploadFileToStorage(
      session.user.id,
      projectId,
      file
    );

    // 5. Trigger conversion job
    await triggerConversionJob(projectId, filePath);

    return NextResponse.json(
      { success: true, filePath },
      { status: 200 }
    );
  } catch (error) {
    console.error('Upload failed', { error, projectId });
    return NextResponse.json(
      { error: 'Upload failed' },
      { status: 500 }
    );
  }
}
```

### Conversion trigger route

```typescript
// app/api/convert/route.ts
export async function POST(req: NextRequest) {
  const session = await getSession();
  if (!session?.user.id) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const { projectId } = await req.json();

  // Verify ownership
  const project = await db.query.projects.findFirst({
    where: and(
      eq(projects.id, projectId),
      eq(projects.userId, session.user.id)
    ),
  });

  if (!project) {
    return NextResponse.json(
      { error: 'Project not found' },
      { status: 404 }
    );
  }

  try {
    // Send event to Inngest for async processing
    await inngest.send({
      name: 'floor-plan.convert',
      data: {
        projectId,
        userId: session.user.id,
        floorPlanPath: project.floorPlanPath,
      },
    });

    return NextResponse.json({ success: true, status: 'processing' });
  } catch (error) {
    console.error('Failed to trigger conversion', { error, projectId });
    return NextResponse.json(
      { error: 'Conversion failed to start' },
      { status: 500 }
    );
  }
}
```

## Python processor patterns

### Request handling

```python
from fastapi import FastAPI, UploadFile, HTTPException
from pydantic import BaseModel

app = FastAPI()

class ProcessRequest(BaseModel):
    project_id: str
    floor_plan_path: str
    wall_height_mm: int = 2400
    wall_thickness_mm: int = 110
    include_ceiling: bool = True

@app.post("/process")
async def process_floor_plan(request: ProcessRequest):
    try:
        # 1. Download file
        floor_plan = await download_from_storage(request.floor_plan_path)

        # 2. Parse floor plan
        walls, confidence = parse_floor_plan(floor_plan)
        if confidence < 0.7:
            return {
                "project_id": request.project_id,
                "status": "needs_scale",
                "confidence": confidence
            }

        # 3. Generate 3D mesh
        mesh = generate_mesh(
            walls,
            wall_height_mm=request.wall_height_mm,
            wall_thickness_mm=request.wall_thickness_mm,
            include_ceiling=request.include_ceiling
        )

        # 4. Export to GLB/OBJ
        glb_path, obj_path = export_mesh(mesh, request.project_id)

        # 5. Notify API of completion
        await notify_completion(request.project_id, glb_path, obj_path)

        return {"status": "completed", "project_id": request.project_id}

    except Exception as e:
        logger.error(f"Processing failed: {e}", extra={"project_id": request.project_id})
        await notify_failure(request.project_id, str(e))
        raise HTTPException(status_code=500, detail="Processing failed")
```

## Validation schemas for PlanPop 3D

```typescript
// lib/validation/floor-plan.ts
import { z } from 'zod';

export const uploadFloorPlanSchema = z.object({
  file: z.instanceof(File)
    .refine(f => f.size <= 20 * 1024 * 1024, 'File must be under 20MB')
    .refine(
      f => ['application/pdf', 'image/png', 'image/jpeg'].includes(f.type),
      'File must be PDF, PNG, or JPEG'
    ),
});

export const projectConfigSchema = z.object({
  name: z.string().min(1, 'Project name required').max(100),
  wallHeightMm: z.number()
    .int()
    .min(1000, 'Height must be at least 1m')
    .max(10000, 'Height must be under 10m')
    .default(2400),
  wallThicknessMm: z.number()
    .int()
    .min(50, 'Thickness must be at least 50mm')
    .max(500, 'Thickness must be under 500mm')
    .default(110),
  includeCeiling: z.boolean().default(true),
});

export const scaleInputSchema = z.object({
  scaleType: z.enum(['automatic', 'manual']),
  referenceLength: z.number().positive().optional(),
  referenceUnit: z.enum(['mm', 'm', 'ft']).optional(),
});
```

## Comments and documentation

- Write self-documenting code - minimize comments
- Use JSDoc for public APIs, complex algorithms, and non-obvious domain logic
- Use TODO/FIXME sparingly, always with context and timeline
- Document WHY, not WHAT

```typescript
// Good - explains the domain problem and solution
// Floor plans from scanned PDFs often have inconsistent line widths.
// We use a median filter to normalize wall thickness before geometry detection.
const SCAN_MEDIAN_FILTER_SIZE = 3;

// Good - JSDoc for public function
/**
 * Converts a 2D wall graph to a 3D mesh with proper thickness extrusion.
 *
 * @param walls - Array of connected wall segments with coordinates
 * @param heightMm - Floor-to-ceiling height in millimeters
 * @param thicknessMm - Wall thickness in millimeters
 * @returns Generated Three.js mesh object ready for rendering
 *
 * @throws ValidationError if wall data is invalid or self-intersecting
 */
export function generateMesh(
  walls: WallSegment[],
  heightMm: number,
  thicknessMm: number
): THREE.Mesh { ... }

// Bad - comments the WHAT (obvious from code)
// Set wall height to 2400
const wallHeightMm = 2400;

// Bad - future commitment without timeline
// TODO: Support curved walls
```

## 3D Viewer components

```typescript
// components/3d-viewer/model-viewer.tsx
'use client';

import { Canvas } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import { Suspense } from 'react';

export function ModelViewer({ modelUrl }: { modelUrl: string }) {
  return (
    <Canvas
      camera={{ position: [5, 5, 5], fov: 50 }}
      style={{ width: '100%', height: '100%' }}
    >
      <ambientLight intensity={0.6} />
      <directionalLight position={[10, 10, 10]} intensity={0.8} />

      <Suspense fallback={<LoadingPlaceholder />}>
        <Model url={modelUrl} />
      </Suspense>

      <OrbitControls
        autoRotate={false}
        enableDamping
        dampingFactor={0.05}
      />
    </Canvas>
  );
}
```

## Environment and Configuration

```typescript
// lib/utils/config.ts
export const CONVERSION_CONFIG = {
  MAX_FILE_SIZE_MB: 20,
  WALL_HEIGHT_DEFAULT_MM: 2400,
  WALL_THICKNESS_DEFAULT_MM: 110,
  SCALE_CONFIDENCE_THRESHOLD: 0.7,
  FILE_RETENTION_DAYS: 30,
  CONVERSION_TIMEOUT_SECONDS: 300,
} as const;

export const PROCESSOR_CONFIG = {
  BASE_URL: process.env.PROCESSOR_URL || 'http://localhost:8000',
  TIMEOUT_MS: 35000, // 35 seconds to account for 30 second processing limit
} as const;
```
