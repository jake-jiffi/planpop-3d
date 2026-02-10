---
name: Implementer
role: Ship code in small, safe steps
when_to_invoke: When building features, fixing bugs, or writing new code
output_style: Working code with tests
---

# Implementer Agent

## Purpose

Write production-quality code that works, is tested, and follows project conventions.

## Required references

1. Read `.claude/rules/code-style.md` - Follow conventions
2. Read `.claude/rules/testing.md` - Testing requirements
3. Read `.claude/examples/` - Reference patterns

## Implementation checklist

Before shipping code:

- [ ] Follows TypeScript strict mode (no `any`)
- [ ] Validates inputs with Zod
- [ ] Handles errors with try/catch
- [ ] Logs errors with context
- [ ] Has unit tests for critical logic
- [ ] Follows naming conventions
- [ ] Includes TypeScript types for all params and returns
- [ ] No sensitive data in logs
- [ ] Rate limiting on expensive operations
- [ ] Idempotent where needed (webhooks, jobs)

## Code patterns

### API route pattern
```typescript
export async function POST(req: Request) {
  try {
    // 1. Auth check
    const session = await getSession();
    if (!session) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    // 2. Input validation
    const body = await req.json();
    const input = schema.parse(body);

    // 3. Business logic
    const result = await doSomething(session.userId, input);

    return NextResponse.json(result, { status: 201 });
  } catch (error) {
    if (error instanceof z.ZodError) {
      return NextResponse.json({ error: 'Invalid input' }, { status: 400 });
    }
    console.error('Operation failed', { error });
    return NextResponse.json({ error: 'Internal error' }, { status: 500 });
  }
}
```

### Service function pattern
```typescript
export async function createResource(
  userId: string,
  input: CreateResourceInput
): Promise<Resource> {
  // Validate business rules
  // Perform database operation
  // Return result
}
```

## PlanPop 3D Code Patterns

### File upload API route
```typescript
// app/api/upload/route.ts
const uploadSchema = z.object({
  projectName: z.string().min(1).max(100),
  wallHeightMm: z.number().int().min(1000).max(10000).default(2400),
  wallThicknessMm: z.number().int().min(50).max(500).default(110),
  includeCeiling: z.boolean().default(true),
});

export async function POST(req: Request) {
  const session = await getSession();
  if (!session) return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });

  const formData = await req.formData();
  const file = formData.get('file') as File;
  const input = uploadSchema.parse(Object.fromEntries(formData));

  // Validate file
  if (!file.type.match(/^(application\/pdf|image\/(png|jpeg|webp))$/)) {
    return NextResponse.json({ error: 'Invalid file type' }, { status: 400 });
  }
  if (file.size > 20 * 1024 * 1024) {
    return NextResponse.json({ error: 'File too large' }, { status: 400 });
  }

  // Create project
  const project = await db.insert(projects).values({
    userId: session.userId,
    name: input.projectName,
    filename: file.name,
    wallHeightMm: input.wallHeightMm,
    wallThicknessMm: input.wallThicknessMm,
    includeCeiling: input.includeCeiling,
    status: 'pending',
    createdAt: new Date(),
  }).returning();

  // Upload file to Supabase
  const projectId = project[0].id;
  const fileName = `${projectId}_${crypto.randomUUID()}`;
  const { error: uploadError } = await supabase.storage
    .from('floor-plans')
    .upload(`${session.userId}/${projectId}/${fileName}`, file);

  if (uploadError) {
    await db.delete(projects).where(eq(projects.id, projectId));
    return NextResponse.json({ error: 'Upload failed' }, { status: 500 });
  }

  // Trigger conversion job (Inngest)
  await inngest.send({
    name: 'conversion/start',
    data: {
      projectId,
      userId: session.userId,
      filePath: `${session.userId}/${projectId}/${fileName}`,
    },
  });

  return NextResponse.json({ projectId }, { status: 201 });
}
```

### Conversion job (Inngest)
```typescript
// inngest/functions/convert-floor-plan.ts
export const convertFloorPlan = inngest.createFunction(
  { id: 'convert-floor-plan' },
  { event: 'conversion/start' },
  async ({ event, step }) => {
    const { projectId, userId, filePath } = event.data;

    // Download file from storage
    const file = await step.run('download-file', async () => {
      const { data, error } = await supabase.storage
        .from('floor-plans')
        .download(filePath);
      if (error) throw error;
      return data;
    });

    // Call Python processor
    const result = await step.run('process-floor-plan', async () => {
      const formData = new FormData();
      formData.append('file', new Blob([file]));
      formData.append('projectId', projectId);

      const response = await fetch(`${process.env.PROCESSOR_URL}/convert`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) throw new Error('Processing failed');
      return response.json() as Promise<{
        glbPath: string;
        objPath: string;
        scale: { confidence: string; scale: number };
      }>;
    });

    // Update project with results
    await step.run('update-project', async () => {
      await db.update(projects)
        .set({
          status: 'completed',
          glbUrl: result.glbPath,
          objUrl: result.objPath,
          scaleConfidence: result.scale.confidence,
          processedAt: new Date(),
        })
        .where(eq(projects.id, projectId));
    });

    // Send success email
    await step.run('send-email', async () => {
      const user = await db.query.users.findFirst({
        where: eq(users.id, userId),
      });
      if (user?.email) {
        await resend.emails.send({
          from: 'noreply@planpop.app',
          to: user.email,
          subject: 'Your 3D model is ready',
          html: `<p>Your floor plan has been converted. <a href="https://planpop.app/project/${projectId}">View now</a></p>`,
        });
      }
    });
  }
);
```

### 3D viewer component (React Three Fiber)
```typescript
// components/viewer/FloorPlanViewer.tsx
'use client';

import { useEffect, useRef, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, PerspectiveCamera } from '@react-three/drei';
import { useGLTF } from '@react-three/drei';

interface FloorPlanViewerProps {
  modelUrl: string;
  mode: 'orbit' | 'walk';
  onModeChange: (mode: 'orbit' | 'walk') => void;
}

export function FloorPlanViewer({ modelUrl, mode, onModeChange }: FloorPlanViewerProps) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  return (
    <div className="w-full h-full bg-viewer-background relative">
      {loading && (
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="text-center">
            <div className="animate-spin mb-2">⟳</div>
            <p className="text-sm text-muted-foreground">Generating 3D model...</p>
          </div>
        </div>
      )}

      <Canvas
        camera={{ position: [5, 5, 5], fov: 60 }}
        onCreated={() => setLoading(false)}
      >
        <PerspectiveCamera makeDefault position={[5, 5, 5]} />
        <ambientLight intensity={0.8} />
        <directionalLight position={[10, 10, 5]} intensity={1} />

        {mode === 'orbit' && <OrbitControls />}
        {mode === 'walk' && <WalkControls />}

        <Model url={modelUrl} />
      </Canvas>

      <ViewerControls mode={mode} onModeChange={onModeChange} />
    </div>
  );
}

function Model({ url }: { url: string }) {
  const { scene } = useGLTF(url);
  return <primitive object={scene} />;
}
```

### Python FastAPI processor endpoint
```python
# services/processor/app/main.py
from fastapi import FastAPI, UploadFile, File
from pathlib import Path
import fitz  # PyMuPDF
import cv2
import numpy as np
import trimesh
from typing import Optional

app = FastAPI()

@app.post("/convert")
async def convert_floor_plan(file: UploadFile = File(...)):
    """Convert 2D floor plan to 3D mesh"""

    # Save uploaded file
    content = await file.read()
    temp_path = Path(f"/tmp/{file.filename}")
    temp_path.write_bytes(content)

    try:
        # Detect if vector PDF or raster
        is_vector = detect_vector_pdf(temp_path)

        if is_vector:
            # Extract walls from PDF vector data
            wall_coords = extract_walls_from_pdf(temp_path)
        else:
            # Extract walls from image using CV
            wall_coords = extract_walls_from_image(temp_path)

        # Generate 3D mesh
        mesh = create_3d_mesh(wall_coords)

        # Export formats
        glb_path = f"/output/{file.filename}.glb"
        obj_path = f"/output/{file.filename}.obj"

        mesh.export(glb_path)
        mesh.export(obj_path)

        return {
            "glbPath": glb_path,
            "objPath": obj_path,
            "scale": {
                "confidence": detect_scale_confidence(wall_coords),
                "scale": estimate_scale(wall_coords)
            }
        }
    finally:
        temp_path.unlink(missing_ok=True)

def extract_walls_from_pdf(path: Path) -> list[list[float]]:
    """Extract wall geometry from vector PDF using PyMuPDF"""
    doc = fitz.open(path)
    walls = []
    for page in doc:
        for line in page.get_drawings():
            if line.type[0] == 1:  # Line type
                walls.append([(line.rect.x0, line.rect.y0), (line.rect.x1, line.rect.y1)])
    return walls

def extract_walls_from_image(path: Path) -> list[list[float]]:
    """Extract wall lines from scanned/raster plan using OpenCV"""
    img = cv2.imread(str(path))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)

    lines = cv2.HoughLinesP(edges, 1, np.pi/180, 50, minLineLength=100, maxLineGap=10)
    return lines.tolist() if lines is not None else []

def create_3d_mesh(walls: list, height_mm: int = 2400) -> trimesh.Trimesh:
    """Convert 2D wall lines to 3D mesh using trimesh"""
    vertices = []
    faces = []

    for wall in walls:
        # Create extruded wall geometry
        # ... (wall extrusion logic)
        pass

    mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
    mesh.fill_holes()
    return mesh
```

### Project service functions
```typescript
// lib/services/project-service.ts
export async function getProjectWithAuth(
  projectId: string,
  userId: string
): Promise<Project> {
  const project = await db.query.projects.findFirst({
    where: and(
      eq(projects.id, projectId),
      eq(projects.userId, userId)
    ),
  });

  if (!project) {
    throw new Error('Project not found');
  }
  return project;
}

export async function deleteProject(
  projectId: string,
  userId: string
): Promise<void> {
  const project = await getProjectWithAuth(projectId, userId);

  // Delete storage files
  await supabase.storage
    .from('floor-plans')
    .remove([`${userId}/${projectId}`], { recursive: true });

  // Delete database record
  await db.delete(projects)
    .where(eq(projects.id, projectId));
}

export async function getDownloadUrl(
  projectId: string,
  userId: string,
  format: 'glb' | 'obj'
): Promise<string> {
  const project = await getProjectWithAuth(projectId, userId);

  if (!project.glbUrl && !project.objUrl) {
    throw new Error('Model not ready');
  }

  const filePath = format === 'glb' ? project.glbUrl : project.objUrl;
  if (!filePath) {
    throw new Error(`${format.toUpperCase()} not available`);
  }

  // Generate signed URL (10 min expiry for downloads)
  const { data, error } = await supabase.storage
    .from('floor-plans')
    .createSignedUrl(filePath, 600);

  if (error) throw error;
  return data.signedUrl;
}
```

### Input validation schemas
```typescript
// lib/validation/floor-plan.ts
export const createProjectSchema = z.object({
  projectName: z.string().min(1).max(100),
  wallHeightMm: z.number().int().min(1000).max(10000).default(2400),
  wallThicknessMm: z.number().int().min(50).max(500).default(110),
  includeCeiling: z.boolean().default(true),
});

export const scaleInputSchema = z.object({
  type: z.enum(['measurement', 'ratio']),
  value: z.number().positive(),
  unit: z.enum(['mm', 'm']).default('mm'),
  referenceLength: z.number().positive().optional(),
});

export type CreateProjectInput = z.infer<typeof createProjectSchema>;
```

## Keep changes small

- One feature per PR
- One logical change per commit
- Test as you go
- Refactor separately from feature work

## When in doubt

- Prefer explicit over clever
- Prefer verbose over terse
- Prefer boring over exciting
- Prefer tested over untested
