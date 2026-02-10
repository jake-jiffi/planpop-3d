import { inngest } from '../../apps/web/lib/inngest/client';

interface ConvertFloorplanEventData {
  projectId: string;
  userId: string;
  scaleMode?: string;
  wallLengthMm?: number;
  scaleRatio?: string;
  wallHeightMm?: number;
  wallThicknessMm?: number;
  includeCeiling?: boolean;
}

/**
 * Inngest function for asynchronous floor plan conversion.
 *
 * This is a stub that will eventually replace the synchronous conversion
 * logic in /api/convert. The Inngest approach provides automatic retries,
 * idempotency, and observability for the conversion pipeline.
 *
 * Trigger event: 'floorplan/convert.requested'
 */
export const convertFloorplan = inngest.createFunction(
  {
    id: 'convert-floorplan',
    retries: 3,
  },
  { event: 'floorplan/convert.requested' },
  async ({ event, step }) => {
    const { projectId, userId } = event.data as ConvertFloorplanEventData;

    // TODO: Move conversion logic from /api/convert route here for async processing.
    //
    // Steps:
    // 1. step.run('parse-floor-plan') → call processor /parse endpoint
    // 2. step.run('generate-model') → call processor /generate endpoint
    // 3. step.run('store-outputs') → save GLB/OBJ/MTL to storage
    // 4. step.run('update-project') → mark project as completed
    //
    // Each step is independently retryable. If step 2 fails, Inngest will
    // retry from step 2, not re-run step 1.

    console.log(`[Inngest] Conversion requested for project: ${projectId}, user: ${userId}`);

    return { projectId, status: 'stub-acknowledged' };
  }
);
