import { NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';

import { getProject, updateProject, storeModelFiles, storeSemanticImage, DEMO_USER_ID } from '@/lib/services/local-storage';
import { parseFloorPlanSemantic, generateModel } from '@/lib/services/processor';
import { DEFAULT_WALL_HEIGHT_MM, DEFAULT_WALL_THICKNESS_MM, DEFAULT_INCLUDE_CEILING } from '@planpop/shared/constants';

import type { GenerateRequest } from '@planpop/shared/types';

// Allow up to 5 minutes for conversion (Gemini + CubiCasa5K + mesh generation)
export const maxDuration = 300;

const convertBodySchema = z.object({
  projectId: z.string().uuid(),
  // Scale is now auto-detected by Gemini from measurements on the floor plan
  // These legacy fields are kept for backwards compatibility but ignored
  scaleMode: z.enum(['measurement', 'ratio']).optional(),
  wallLengthMm: z.coerce.number().positive().nullable().optional(),
  scaleRatio: z.string().nullable().optional(),
  // Wall configuration
  wallHeightMm: z.number().int().min(1000).max(10000).optional(),
  wallThicknessMm: z.number().int().min(50).max(500).optional(),
  includeCeiling: z.boolean().optional(),
});

interface ConvertSuccessResponse {
  success: true;
  status: string;
  projectId: string;
  detectedAreaSqm: number | null;
  wallCount: number | null;
  geminiUsed: boolean;
  elementsDetected: number;
  roomsDetected: number;
  processingTimeMs: number;
}

interface ConvertErrorResponse {
  success: false;
  error: string;
}

type ConvertResponse = ConvertSuccessResponse | ConvertErrorResponse;

/**
 * Scale is now automatically detected by Gemini from measurements on the floor plan.
 * The parseResult.scaleValue contains mm per pixel, detected from:
 * - Room dimension labels (e.g., "3.5m x 4.2m")
 * - Wall length annotations
 * - Area labels (e.g., "15 m²")
 * - Scale bars or notations
 * - Contextual inference from standard element sizes (doors ~820mm)
 *
 * If Gemini can't detect scale, it defaults to 1:100 (conservative).
 */

/**
 * POST /api/convert
 *
 * Triggers floor plan conversion for a project. Calls the Python processor
 * to parse the floor plan and generate 3D model files (GLB, OBJ, MTL).
 *
 * Body (JSON):
 *   - projectId: UUID of the project to convert
 *   - scaleMode: 'measurement' | 'ratio' (optional, default 'measurement')
 *   - wallLengthMm: known wall length in mm (for measurement mode)
 *   - scaleRatio: ratio string like "1:100" (for ratio mode)
 *   - wallHeightMm: floor-to-ceiling height (optional, default 2400)
 *   - wallThicknessMm: wall thickness (optional, default 110)
 *   - includeCeiling: whether to cap walls (optional, default false)
 */
export async function POST(req: NextRequest): Promise<NextResponse<ConvertResponse>> {
  let projectId: string | undefined;

  try {
    const body: unknown = await req.json();

    const parsed = convertBodySchema.safeParse(body);
    if (!parsed.success) {
      const firstError = parsed.error.errors[0]?.message ?? 'Invalid request body';
      return NextResponse.json(
        { success: false, error: firstError },
        { status: 400 }
      );
    }

    const {
      projectId: pid,
      wallHeightMm,
      wallThicknessMm,
      includeCeiling,
    } = parsed.data;
    projectId = pid;

    // TODO: Replace DEMO_USER_ID with real user from Supabase Auth session
    const project = await getProject(DEMO_USER_ID, projectId);

    if (!project.inputFilePath) {
      return NextResponse.json(
        { success: false, error: 'No floor plan file uploaded for this project.' },
        { status: 400 }
      );
    }

    // Mark project as processing
    await updateProject(DEMO_USER_ID, projectId, {
      status: 'processing',
      processingStartedAt: new Date().toISOString(),
      wallHeightMm: wallHeightMm ?? project.wallHeightMm ?? DEFAULT_WALL_HEIGHT_MM,
      wallThicknessMm: wallThicknessMm ?? project.wallThicknessMm ?? DEFAULT_WALL_THICKNESS_MM,
      includeCeiling: includeCeiling ?? project.includeCeiling ?? DEFAULT_INCLUDE_CEILING,
    });

    // Step 1: Parse the floor plan via the Gemini + CubiCasa5K semantic pipeline
    console.log('Starting semantic analysis with Gemini 3 Pro...');
    const parseResult = await parseFloorPlanSemantic(project.inputFilePath, {
      useFallback: true,
      combinationMode: 'semantic_priority',
    });

    console.log(`Semantic analysis complete: geminiUsed=${parseResult.geminiUsed}, elements=${parseResult.elements.length}, rooms=${parseResult.rooms.length}, walls=${parseResult.walls.length}`);

    // Update project with parse metadata (including page dimensions for floor plan overlay)
    await updateProject(DEMO_USER_ID, projectId, {
      inputFileType: 'image', // Semantic pipeline processes as image
      scaleConfidence: parseResult.scaleConfidence,
      scaleValue: parseResult.scaleValue,
      pageWidth: parseResult.pageWidth,
      pageHeight: parseResult.pageHeight,
    });

    // Step 2: Generate the 3D model using Gemini's auto-detected scale
    // parseResult.scaleValue is mm per pixel, detected from measurements on the floor plan
    // Default to 1:100 scale (~17mm/pixel) if no scale was detected
    const defaultScaleValue = 17.0; // 1:100 at ~96 DPI
    const scaleValue = parseResult.scaleValue ?? defaultScaleValue;

    console.log(`Using scale: ${scaleValue} mm/pixel (confidence: ${parseResult.scaleConfidence})`);

    const generateRequest: GenerateRequest = {
      walls: parseResult.walls,
      wallHeightMm: wallHeightMm ?? project.wallHeightMm ?? DEFAULT_WALL_HEIGHT_MM,
      wallThicknessMm: wallThicknessMm ?? project.wallThicknessMm ?? DEFAULT_WALL_THICKNESS_MM,
      includeCeiling: includeCeiling ?? project.includeCeiling ?? DEFAULT_INCLUDE_CEILING,
      scaleValue,
      pageWidth: parseResult.pageWidth,
      pageHeight: parseResult.pageHeight,
    };

    const generateResult = await generateModel(generateRequest);

    // Step 3: Decode model data and store files
    // GLB is base64-encoded binary; OBJ and MTL are plain text
    const glbBuffer = Buffer.from(generateResult.glbData, 'base64');
    const objBuffer = Buffer.from(generateResult.objData, 'utf-8');
    const mtlBuffer = Buffer.from(generateResult.mtlData, 'utf-8');

    const { glbPath, objPath, mtlPath } = await storeModelFiles(
      DEMO_USER_ID,
      projectId,
      {
        glbData: glbBuffer,
        objData: objBuffer,
        mtlData: mtlBuffer,
      }
    );

    // Step 4: Store the semantic image (Gemini's color-coded floor plan)
    let semanticImagePath: string | null = null;
    if (parseResult.semanticImageBase64 && parseResult.semanticImageBase64.length > 100) {
      semanticImagePath = await storeSemanticImage(
        DEMO_USER_ID,
        projectId,
        parseResult.semanticImageBase64
      );
      console.log(`Semantic image stored at: ${semanticImagePath}`);
    }

    // Step 5: Update project as completed with all metadata
    await updateProject(DEMO_USER_ID, projectId, {
      status: 'completed',
      modelGlbPath: glbPath,
      modelObjPath: objPath,
      modelMtlPath: mtlPath,
      semanticImagePath,
      geminiUsed: parseResult.geminiUsed,
      elementsDetected: parseResult.elements.length,
      roomsDetected: parseResult.rooms.length,
      detectedAreaSqm: generateResult.detectedAreaSqm,
      processingCompletedAt: new Date().toISOString(),
      errorMessage: null,
    });

    return NextResponse.json(
      {
        success: true,
        status: 'completed',
        projectId,
        detectedAreaSqm: generateResult.detectedAreaSqm,
        wallCount: generateResult.wallCount,
        geminiUsed: parseResult.geminiUsed,
        elementsDetected: parseResult.elements.length,
        roomsDetected: parseResult.rooms.length,
        processingTimeMs: parseResult.processingTimeMs,
      },
      { status: 200 }
    );
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error during conversion';
    console.error('Conversion failed', { error: message, projectId });

    // Try to update project status to failed
    if (projectId) {
      try {
        await updateProject(DEMO_USER_ID, projectId, {
          status: 'failed',
          errorMessage: message,
          processingCompletedAt: new Date().toISOString(),
        });
      } catch (updateError) {
        console.error('Failed to update project status after error', {
          projectId,
          updateError: updateError instanceof Error ? updateError.message : updateError,
        });
      }
    }

    return NextResponse.json(
      { success: false, error: `Conversion failed: ${message}` },
      { status: 500 }
    );
  }
}
