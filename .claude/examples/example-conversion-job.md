# Example: Inngest Conversion Job - PlanPop 3D

Background job that processes uploaded floor plans and generates 3D models.

## File location

`inngest/functions/floor-plan-conversion.ts`

## Implementation

```typescript
import { EventSchemas, Inngest } from 'inngest';
import { z } from 'zod';

// Initialize Inngest client
const inngest = new Inngest({
  id: 'planpop-3d',
  eventKey: process.env.INNGEST_EVENT_KEY,
});

// Define event schema
const eventSchema = {
  'floor-plan.convert': {
    data: z.object({
      projectId: z.string().uuid(),
      userId: z.string(),
      floorPlanPath: z.string(),
      wallHeightMm: z.number().int().min(1000).max(10000).default(2400),
      wallThicknessMm: z.number().int().default(110),
      includeCeiling: z.boolean().default(true),
    }),
  },
};

/**
 * Floor plan conversion job
 *
 * Triggers on: User uploads a floor plan
 *
 * Steps:
 * 1. Download floor plan from Supabase Storage
 * 2. Parse PDF/image to extract wall geometry
 * 3. Generate 3D mesh from walls
 * 4. Export to GLB and OBJ formats
 * 5. Upload outputs to storage
 * 6. Update project record with completion status
 *
 * Retries: Up to 3 times with exponential backoff
 * Timeout: 300 seconds (5 minutes)
 */
export const floorPlanConversion = inngest.createFunction(
  {
    id: 'floor-plan-conversion',
    name: 'Convert Floor Plan to 3D Model',
    idempotency: 'projectId', // Don't run twice for same project
    retryPolicy: {
      initialDelayMs: 1000,
      maxAttempts: 3,
      multiplier: 2, // 1s, 2s, 4s
    },
  },
  { event: 'floor-plan.convert' },
  async ({ event, step, logger }) => {
    const { projectId, userId, floorPlanPath, wallHeightMm, wallThicknessMm, includeCeiling } = event.data;

    logger.info('Starting floor plan conversion', {
      projectId,
      userId,
      floorPlanPath,
    });

    try {
      // Step 1: Download file from Supabase Storage
      const floorPlanBuffer = await step.run(
        'download-floor-plan',
        async () => {
          logger.info('Downloading floor plan from storage', { floorPlanPath });

          const response = await fetch(
            `${process.env.SUPABASE_URL}/storage/v1/b/files/o/${encodeURIComponent(floorPlanPath)}`,
            {
              headers: {
                Authorization: `Bearer ${process.env.SUPABASE_SERVICE_ROLE_KEY}`,
              },
            }
          );

          if (!response.ok) {
            throw new Error(
              `Failed to download file: ${response.status} ${response.statusText}`
            );
          }

          return await response.arrayBuffer();
        }
      );

      logger.info('Floor plan downloaded', {
        projectId,
        size: floorPlanBuffer.byteLength,
      });

      // Step 2: Call Python processor to parse geometry
      const geometryResult = await step.run(
        'detect-geometry',
        async () => {
          logger.info('Starting geometry detection', { projectId });

          const response = await fetch(`${process.env.PROCESSOR_URL}/process`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              project_id: projectId,
              floor_plan_data: Buffer.from(floorPlanBuffer).toString('base64'),
              wall_height_mm: wallHeightMm,
              wall_thickness_mm: wallThicknessMm,
              include_ceiling: includeCeiling,
            }),
            // Timeout: processing has a 120 second limit, we wait up to 130
            signal: AbortSignal.timeout(130000),
          });

          if (!response.ok) {
            const error = await response.text();
            logger.error('Processor returned error', {
              projectId,
              status: response.status,
              error,
            });
            throw new Error(`Processor failed: ${response.status} - ${error}`);
          }

          return await response.json();
        }
      );

      logger.info('Geometry detection completed', {
        projectId,
        confidence: geometryResult.confidence,
        status: geometryResult.status,
      });

      // Check if processor could auto-detect scale
      if (geometryResult.status === 'needs_scale') {
        logger.warn('Low confidence scale detection', {
          projectId,
          confidence: geometryResult.confidence,
        });

        // Update project status to wait for user input
        await updateProjectStatus(projectId, 'needs_scale', {
          confidence: geometryResult.confidence,
          message: 'Please provide a scale reference for accurate 3D model',
        });

        return {
          status: 'needs_scale',
          projectId,
          message: 'User needs to provide scale information',
        };
      }

      if (geometryResult.status !== 'completed') {
        throw new Error(
          `Unexpected processor status: ${geometryResult.status}`
        );
      }

      // Step 3: Generate mesh (processor already did this, just get paths)
      const outputGlbPath = geometryResult.output_glb_path;
      const outputObjPath = geometryResult.output_obj_path;

      if (!outputGlbPath || !outputObjPath) {
        throw new Error('Processor did not return output file paths');
      }

      logger.info('Mesh generation completed', {
        projectId,
        glbPath: outputGlbPath,
        objPath: outputObjPath,
      });

      // Step 4: Verify outputs exist in storage
      const outputsVerified = await step.run(
        'verify-outputs',
        async () => {
          logger.info('Verifying output files', { projectId });

          // Verify GLB exists
          const glbExists = await fileExists(outputGlbPath);
          if (!glbExists) {
            throw new Error(`Output GLB file not found: ${outputGlbPath}`);
          }

          // Verify OBJ exists
          const objExists = await fileExists(outputObjPath);
          if (!objExists) {
            throw new Error(`Output OBJ file not found: ${outputObjPath}`);
          }

          logger.info('Output files verified', { projectId });
          return true;
        }
      );

      // Step 5: Update project record as completed
      await step.run('update-project-status', async () => {
        logger.info('Updating project status', {
          projectId,
          status: 'completed',
        });

        await updateProjectStatus(projectId, 'completed', {
          glbPath: outputGlbPath,
          objPath: outputObjPath,
        });
      });

      // Step 6: Send completion notification email
      await step.run('send-completion-email', async () => {
        logger.info('Sending completion email', { projectId, userId });

        const { db } = await import('@/lib/db/client');
        const { projects } = await import('@/lib/db/schema');

        // Get project details
        const project = await db.query.projects.findFirst({
          where: (projects, { eq }) => eq(projects.id, projectId),
        });

        if (!project) {
          logger.warn('Project not found for email', { projectId });
          return;
        }

        // Queue email
        const { Resend } = await import('resend');
        const resend = new Resend(process.env.RESEND_API_KEY);

        try {
          await resend.emails.send({
            from: 'noreply@planpop3d.com',
            to: project.userEmail,
            subject: `Your 3D model is ready: ${project.name}`,
            html: `
              <h2>Your 3D model is ready!</h2>
              <p>Your floor plan has been converted to an interactive 3D model.</p>
              <p><a href="https://planpop3d.com/project/${projectId}">View your model</a></p>
              <p>You can download the model in GLB or OBJ format.</p>
            `,
          });

          logger.info('Completion email sent', { projectId, userId });
        } catch (error) {
          logger.error('Failed to send completion email', {
            projectId,
            error: error instanceof Error ? error.message : String(error),
          });
          // Don't fail conversion if email fails
        }
      });

      logger.info('Floor plan conversion completed successfully', {
        projectId,
        userId,
      });

      return {
        status: 'completed',
        projectId,
        glbPath: outputGlbPath,
        objPath: outputObjPath,
      };
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : String(error);

      logger.error('Floor plan conversion failed', {
        projectId,
        userId,
        error: errorMessage,
        stack: error instanceof Error ? error.stack : undefined,
      });

      // Update project status with error
      await updateProjectStatus(projectId, 'failed', {
        message: getErrorMessage(errorMessage),
        error: errorMessage,
      });

      // Rethrow to trigger retry
      throw error;
    }
  }
);

/**
 * Helper: Update project status in database
 */
async function updateProjectStatus(
  projectId: string,
  status: string,
  metadata: Record<string, unknown>
) {
  try {
    const { db } = await import('@/lib/db/client');
    const { projects } = await import('@/lib/db/schema');

    await db
      .update(projects)
      .set({
        status: status as any,
        ...(status === 'completed' && {
          outputGlbPath: metadata.glbPath,
          outputObjPath: metadata.objPath,
        }),
        ...(status === 'failed' && {
          errorMessage: metadata.message as string,
        }),
        ...(status === 'needs_scale' && {
          scaleConfidence: metadata.confidence as number,
        }),
        updatedAt: new Date(),
      })
      .where((projects) => projects.id === projectId);
  } catch (error) {
    console.error('Failed to update project status', {
      projectId,
      status,
      error: error instanceof Error ? error.message : String(error),
    });
    throw error;
  }
}

/**
 * Helper: Check if file exists in storage
 */
async function fileExists(filePath: string): Promise<boolean> {
  try {
    const response = await fetch(
      `${process.env.SUPABASE_URL}/storage/v1/b/files/o/${encodeURIComponent(filePath)}`,
      {
        method: 'HEAD',
        headers: {
          Authorization: `Bearer ${process.env.SUPABASE_SERVICE_ROLE_KEY}`,
        },
      }
    );
    return response.ok;
  } catch {
    return false;
  }
}

/**
 * Helper: Convert processor error message to user-friendly message
 */
function getErrorMessage(error: string): string {
  if (error.includes('password protected')) {
    return 'Floor plan is password protected. Please remove protection and try again.';
  }
  if (error.includes('format not supported')) {
    return 'Floor plan format is not supported. Please use a PDF or image.';
  }
  if (error.includes('Unable to extract')) {
    return 'Could not detect walls in this floor plan. Ensure the plan is clear and use consistent line styles.';
  }
  if (error.includes('Timeout')) {
    return 'Processing took too long. Please try with a simpler floor plan.';
  }
  if (error.includes('memory')) {
    return 'Processing failed due to system resources. Please try again later.';
  }
  return 'Conversion failed. Please check your floor plan and try again.';
}

/**
 * Function to trigger conversion job from API
 *
 * Usage in API route:
 * ```typescript
 * await triggerConversion({
 *   projectId: 'uuid',
 *   userId: 'user-uuid',
 *   floorPlanPath: 'uploads/user-id/project-id/plan.pdf',
 * });
 * ```
 */
export async function triggerConversion(data: {
  projectId: string;
  userId: string;
  floorPlanPath: string;
  wallHeightMm?: number;
}) {
  return await inngest.send({
    name: 'floor-plan.convert',
    data: {
      ...data,
      wallHeightMm: data.wallHeightMm || 2400,
      wallThicknessMm: 110,
      includeCeiling: true,
    },
  });
}

export { inngest };
```

## Python processor endpoint

The processor receives the floor plan and returns geometry:

```python
# services/processor/routes/process.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from processing.floor_plan_parser import parse_floor_plan
from processing.geometry_detector import detect_walls
from processing.mesh_generator import generate_mesh

class ProcessRequest(BaseModel):
    project_id: str
    floor_plan_data: str  # base64 encoded
    wall_height_mm: int = 2400
    wall_thickness_mm: int = 110
    include_ceiling: bool = True

class ProcessResponse(BaseModel):
    status: str  # "completed" | "needs_scale" | "failed"
    output_glb_path: str = None
    output_obj_path: str = None
    confidence: float = None
    message: str = None

@app.post("/process")
async def process_floor_plan(request: ProcessRequest) -> ProcessResponse:
    """
    Process floor plan and generate 3D model
    """
    try:
        # Decode base64
        floor_plan_bytes = base64.b64decode(request.floor_plan_data)

        # Parse floor plan (PDF or image)
        floor_plan, file_type = parse_floor_plan(floor_plan_bytes)

        # Detect wall geometry
        walls, confidence = detect_walls(floor_plan, file_type)

        # If low confidence, ask user to provide scale
        if confidence < 0.7:
            return ProcessResponse(
                status="needs_scale",
                confidence=confidence,
                message="Low confidence scale detection"
            )

        # Generate 3D mesh
        mesh = generate_mesh(
            walls=walls,
            height_mm=request.wall_height_mm,
            thickness_mm=request.wall_thickness_mm,
            include_ceiling=request.include_ceiling
        )

        # Export to formats
        glb_path = f"outputs/{request.project_id}/model.glb"
        obj_path = f"outputs/{request.project_id}/model.obj"

        mesh.export(glb_path)
        mesh.export(obj_path)

        return ProcessResponse(
            status="completed",
            output_glb_path=glb_path,
            output_obj_path=obj_path,
            confidence=confidence
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

## Usage notes

### Event payload

```typescript
{
  projectId: string;      // UUID of project
  userId: string;         // UUID of user
  floorPlanPath: string;  // Path in Supabase Storage (e.g., "uploads/user-id/project-id/plan.pdf")
  wallHeightMm: number;   // Floor-to-ceiling height (default: 2400)
  wallThicknessMm: number; // Wall thickness (default: 110)
  includeCeiling: boolean; // Add ceiling surface (default: true)
}
```

### Job status tracking

In the database, check `projects.status`:

- `pending` → Job queued in Inngest
- `processing` → Conversion running
- `needs_scale` → Processor detected low confidence, waiting for user input
- `completed` → 3D model ready, outputs in storage
- `failed` → Conversion failed, error_message contains reason

### Retries

If the job fails, Inngest will retry automatically:
- 1st attempt: Immediate
- 2nd attempt: After 1 second
- 3rd attempt: After 2 seconds
- Then fails permanently

### Monitoring

Monitor conversion jobs in Inngest dashboard:
- https://app.inngest.com → floor-plan-conversion
- Filter by status: pending, completed, failed
- View logs and error details

### Error handling

Common errors and handling:

| Error | Cause | User message |
|-------|-------|--------------|
| File not found | Storage issue | "File lost, please re-upload" |
| Parser failed | Bad PDF/image | "Floor plan format not supported" |
| Low confidence | Can't detect walls | "Please provide scale reference" |
| Timeout | Too complex | "Floor plan too complex, try simpler plan" |
| Memory error | Large file | "File too large, reduce resolution" |

