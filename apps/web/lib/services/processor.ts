import { readFile } from 'fs/promises';
import { basename, extname } from 'path';

import type {
  ParseResult,
  GenerateRequest,
  GenerateResult,
  ScaleConfidence,
  InputFileType,
  WallSegment,
  SemanticParseResult,
  SemanticElement,
  RoomInfo,
} from '@planpop/shared/types';

const PROCESSOR_URL = process.env.PROCESSOR_URL || 'http://localhost:8000';

/** Map file extension to MIME type for processor uploads. */
const EXT_TO_MIME: Record<string, string> = {
  '.pdf': 'application/pdf',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
};

/** Timeout for processor requests (3 minutes to cover Gemini + processing). */
const PROCESSOR_TIMEOUT_MS = 180_000;

/** Python ParseResponse shape (snake_case). */
interface ProcessorParseResponse {
  file_type: string;
  walls: { x1: number; y1: number; x2: number; y2: number; thickness: number }[];
  raw_lines: { x1: number; y1: number; x2: number; y2: number }[];
  scale: {
    pixels_per_mm: number | null;
    confidence: string;
    detected_reference: string | null;
  };
  page_width: number;
  page_height: number;
}

/** Python GenerateResponse shape (snake_case). */
interface ProcessorGenerateResponse {
  glb_base64: string;
  obj_data: string;
  mtl_data: string;
  vertex_count: number;
  face_count: number;
}

/** Map Python file_type to TypeScript InputFileType. */
function mapFileType(pythonType: string): InputFileType {
  const mapping: Record<string, InputFileType> = {
    vector_pdf: 'pdf_vector',
    raster_pdf: 'pdf_scanned',
    image: 'image',
  };
  return mapping[pythonType] ?? 'image';
}

/**
 * Calls POST /parse on the Python processor with the uploaded floor plan file.
 *
 * Translates the Python snake_case response to TypeScript camelCase.
 */
export async function parseFloorPlan(filePath: string): Promise<ParseResult> {
  const fileBuffer = await readFile(filePath);
  const fileName = basename(filePath);

  const mimeType = EXT_TO_MIME[extname(fileName).toLowerCase()] || 'application/octet-stream';
  const blob = new Blob([fileBuffer], { type: mimeType });
  const formData = new FormData();
  formData.append('file', blob, fileName);

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), PROCESSOR_TIMEOUT_MS);

  try {
    const response = await fetch(`${PROCESSOR_URL}/parse`, {
      method: 'POST',
      body: formData,
      signal: controller.signal,
    });

    if (!response.ok) {
      const errorText = await response.text().catch(() => 'Unknown error');
      throw new Error(
        `Processor /parse failed with status ${response.status}: ${errorText}`
      );
    }

    const raw = (await response.json()) as ProcessorParseResponse;

    // Translate to TypeScript ParseResult
    const result: ParseResult = {
      walls: raw.walls.map((w): WallSegment => ({
        x1: w.x1,
        y1: w.y1,
        x2: w.x2,
        y2: w.y2,
        thickness: w.thickness,
      })),
      fileType: mapFileType(raw.file_type),
      pageWidth: raw.page_width,
      pageHeight: raw.page_height,
      scaleDetected: raw.scale.pixels_per_mm != null,
      scaleValue: raw.scale.pixels_per_mm != null ? (1.0 / raw.scale.pixels_per_mm) : null,
      scaleConfidence: raw.scale.confidence as ScaleConfidence,
    };

    return result;
  } finally {
    clearTimeout(timeout);
  }
}

/**
 * Calls POST /generate on the Python processor with wall data and settings.
 *
 * Translates camelCase request to snake_case for Python, and snake_case
 * response back to camelCase.
 */
export async function generateModel(request: GenerateRequest): Promise<GenerateResult> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), PROCESSOR_TIMEOUT_MS);

  // Translate camelCase to snake_case for Python
  const pythonBody = {
    walls: request.walls,
    wall_height_mm: request.wallHeightMm,
    wall_thickness_mm: request.wallThicknessMm,
    scale_value: request.scaleValue,
    include_ceiling: request.includeCeiling,
    include_floor: false,  // Disabled - floor plan overlay provides visual reference
  };

  try {
    const response = await fetch(`${PROCESSOR_URL}/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(pythonBody),
      signal: controller.signal,
    });

    if (!response.ok) {
      const errorText = await response.text().catch(() => 'Unknown error');
      throw new Error(
        `Processor /generate failed with status ${response.status}: ${errorText}`
      );
    }

    const raw = (await response.json()) as ProcessorGenerateResponse;

    // Translate to TypeScript GenerateResult
    const result: GenerateResult = {
      glbData: raw.glb_base64,
      objData: raw.obj_data,
      mtlData: raw.mtl_data,
      detectedAreaSqm: 0, // Not computed by processor yet
      wallCount: request.walls.length,
    };

    return result;
  } finally {
    clearTimeout(timeout);
  }
}

/**
 * Checks whether the Python processor service is reachable.
 */
export async function checkProcessorHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${PROCESSOR_URL}/health`, {
      method: 'GET',
      signal: AbortSignal.timeout(5_000),
    });
    return response.ok;
  } catch {
    return false;
  }
}

// ============================================================================
// SEMANTIC PARSING (Gemini + CubiCasa5K hybrid pipeline)
// ============================================================================

/** Python SemanticParseResponse shape (snake_case). */
interface ProcessorSemanticParseResponse {
  page_width: number;
  page_height: number;
  elements: {
    id: string;
    type: string;
    confidence: number;
    reasoning?: string;
    geometry: {
      type: string;
      coordinates?: number[][];
      x?: number;
      y?: number;
      width?: number;
      height?: number;
      x1?: number;
      y1?: number;
      x2?: number;
      y2?: number;
    };
    properties?: {
      thickness_px?: number;
      width_m?: number;
      height_m?: number;
      opens_to?: string;
      swing_direction?: string;
    };
  }[];
  rooms: {
    id: string;
    type: string;
    boundary_polygon: number[][];
    area_sqm?: number;
    name?: string;
  }[];
  semantic_image_base64: string;
  original_image_base64: string;
  walls: { x1: number; y1: number; x2: number; y2: number; thickness: number }[];
  raw_lines: { x1: number; y1: number; x2: number; y2: number }[];
  scale: {
    pixels_per_mm: number | null;
    confidence: string;
    detected_reference: string | null;
  };
  gemini_used: boolean;
  fallback_used: boolean;
  processing_time_ms: number;
  processing_notes: string[];
}

/** Timeout for semantic parsing (5 minutes to cover Gemini 3 Pro analysis). */
const SEMANTIC_PROCESSOR_TIMEOUT_MS = 300_000;

/**
 * Calls POST /parse/semantic on the Python processor with the floor plan file.
 *
 * This uses the Gemini + CubiCasa5K hybrid pipeline for enhanced semantic
 * understanding of the floor plan.
 *
 * @param filePath - Path to the floor plan file
 * @param options - Optional configuration
 * @returns SemanticParseResult with elements, semantic image, and walls
 */
export async function parseFloorPlanSemantic(
  filePath: string,
  options: {
    useFallback?: boolean;
    combinationMode?: 'semantic_priority' | 'intersection' | 'union';
  } = {}
): Promise<SemanticParseResult> {
  const { useFallback = true, combinationMode = 'semantic_priority' } = options;

  const fileBuffer = await readFile(filePath);
  const fileName = basename(filePath);

  const mimeType = EXT_TO_MIME[extname(fileName).toLowerCase()] || 'application/octet-stream';
  const blob = new Blob([fileBuffer], { type: mimeType });
  const formData = new FormData();
  formData.append('file', blob, fileName);

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), SEMANTIC_PROCESSOR_TIMEOUT_MS);

  // Build query string
  const queryParams = new URLSearchParams({
    use_fallback: String(useFallback),
    combination_mode: combinationMode,
  });

  try {
    const response = await fetch(
      `${PROCESSOR_URL}/parse/semantic?${queryParams.toString()}`,
      {
        method: 'POST',
        body: formData,
        signal: controller.signal,
      }
    );

    if (!response.ok) {
      const errorText = await response.text().catch(() => 'Unknown error');
      throw new Error(
        `Processor /parse/semantic failed with status ${response.status}: ${errorText}`
      );
    }

    const raw = (await response.json()) as ProcessorSemanticParseResponse;

    // Translate to TypeScript SemanticParseResult
    const result: SemanticParseResult = {
      pageWidth: raw.page_width,
      pageHeight: raw.page_height,
      elements: raw.elements.map((e): SemanticElement => ({
        id: e.id,
        type: e.type as SemanticElement['type'],
        confidence: e.confidence,
        reasoning: e.reasoning,
        geometry: {
          type: e.geometry.type as 'polygon' | 'rectangle' | 'line',
          coordinates: e.geometry.coordinates,
          x: e.geometry.x,
          y: e.geometry.y,
          width: e.geometry.width,
          height: e.geometry.height,
          x1: e.geometry.x1,
          y1: e.geometry.y1,
          x2: e.geometry.x2,
          y2: e.geometry.y2,
        },
        properties: e.properties ? {
          thicknessPx: e.properties.thickness_px,
          widthM: e.properties.width_m,
          heightM: e.properties.height_m,
          opensTo: e.properties.opens_to,
          swingDirection: e.properties.swing_direction as 'left' | 'right' | 'none' | undefined,
        } : undefined,
      })),
      rooms: raw.rooms.map((r): RoomInfo => ({
        id: r.id,
        type: r.type as RoomInfo['type'],
        boundaryPolygon: r.boundary_polygon,
        areaSqm: r.area_sqm,
        name: r.name,
      })),
      semanticImageBase64: raw.semantic_image_base64,
      originalImageBase64: raw.original_image_base64,
      walls: raw.walls.map((w): WallSegment => ({
        x1: w.x1,
        y1: w.y1,
        x2: w.x2,
        y2: w.y2,
        thickness: w.thickness,
      })),
      scaleDetected: raw.scale.pixels_per_mm != null,
      scaleValue: raw.scale.pixels_per_mm != null ? (1.0 / raw.scale.pixels_per_mm) : null,
      scaleConfidence: raw.scale.confidence as ScaleConfidence,
      geminiUsed: raw.gemini_used,
      fallbackUsed: raw.fallback_used,
      processingTimeMs: raw.processing_time_ms,
      processingNotes: raw.processing_notes,
    };

    return result;
  } finally {
    clearTimeout(timeout);
  }
}

/**
 * Checks whether the semantic pipeline is available.
 */
export async function checkSemanticPipelineHealth(): Promise<{
  geminiApiKeyConfigured: boolean;
  cubicasaModelAvailable: boolean;
  semanticPipelineReady: boolean;
  fallbackReady: boolean;
}> {
  try {
    const response = await fetch(`${PROCESSOR_URL}/parse/semantic/health`, {
      method: 'GET',
      signal: AbortSignal.timeout(5_000),
    });
    if (!response.ok) {
      throw new Error(`Health check failed: ${response.status}`);
    }
    const data = await response.json();
    return {
      geminiApiKeyConfigured: data.gemini_api_key_configured,
      cubicasaModelAvailable: data.cubicasa_model_available,
      semanticPipelineReady: data.semantic_pipeline_ready,
      fallbackReady: data.fallback_ready,
    };
  } catch {
    return {
      geminiApiKeyConfigured: false,
      cubicasaModelAvailable: false,
      semanticPipelineReady: false,
      fallbackReady: false,
    };
  }
}
