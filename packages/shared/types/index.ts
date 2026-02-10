export type ProjectStatus = 'pending' | 'processing' | 'completed' | 'failed';

export type ScaleConfidence = 'high' | 'medium' | 'low';

export type InputFileType = 'pdf_vector' | 'pdf_scanned' | 'image';

export type WallHeightPreset = 2400 | 2700 | 3000;

export type WallThicknessPreset = 90 | 110 | 140;

export interface Project {
  id: string;
  userId: string;
  name: string;
  status: ProjectStatus;
  inputFilePath: string | null;
  inputFileType: InputFileType | null;
  scaleValue: number | null;
  scaleUnit: string;
  scaleConfidence: ScaleConfidence | null;
  wallHeightMm: number;
  wallThicknessMm: number;
  includeCeiling: boolean;
  detectedAreaSqm: number | null;
  /** Original floor plan width in pixels (for overlay sizing) */
  pageWidth: number | null;
  /** Original floor plan height in pixels (for overlay sizing) */
  pageHeight: number | null;
  modelGlbPath: string | null;
  modelObjPath: string | null;
  modelMtlPath: string | null;
  /** Path to the Gemini-generated semantic floor plan image */
  semanticImagePath: string | null;
  readmePath: string | null;
  /** Whether Gemini 3 Pro was used for semantic analysis */
  geminiUsed: boolean | null;
  /** Number of semantic elements detected by Gemini */
  elementsDetected: number | null;
  /** Number of rooms detected by Gemini */
  roomsDetected: number | null;
  errorMessage: string | null;
  processingStartedAt: string | null;
  processingCompletedAt: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface ParseResult {
  walls: WallSegment[];
  fileType: InputFileType;
  pageWidth: number;
  pageHeight: number;
  scaleDetected: boolean;
  scaleValue: number | null;
  scaleConfidence: ScaleConfidence;
}

export interface WallSegment {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  thickness: number;
}

export interface GenerateRequest {
  walls: WallSegment[];
  wallHeightMm: number;
  wallThicknessMm: number;
  includeCeiling: boolean;
  scaleValue: number;
  pageWidth: number;
  pageHeight: number;
}

export interface GenerateResult {
  glbData: string; // base64
  objData: string;
  mtlData: string;
  detectedAreaSqm: number;
  wallCount: number;
}

export interface OrderStatus {
  id: string;
  status: 'pending' | 'completed' | 'refunded';
  amountCents: number;
  currency: string;
}

export interface CreditBalance {
  userId: string;
  balance: number;
}

// ============================================================================
// SEMANTIC FLOOR PLAN ANALYSIS TYPES
// ============================================================================

export type ElementType =
  // Structural elements (Red family)
  | 'exterior_wall'
  | 'interior_wall'
  | 'load_bearing_wall'
  // Openings (Blue family)
  | 'window'
  | 'sliding_door'
  | 'hinged_door'
  | 'bi_fold_door'
  | 'pocket_door'
  | 'garage_door'
  | 'door_swing_arc'
  // Bathroom elements (Cyan/Teal family)
  | 'shower_screen'
  | 'bath_glass'
  | 'toilet'
  | 'bathtub'
  | 'sink_bathroom'
  | 'shower_base'
  // Kitchen elements (Orange family)
  | 'kitchen_counter'
  | 'kitchen_island'
  | 'sink_kitchen'
  | 'stove_cooktop'
  | 'refrigerator'
  | 'dishwasher'
  | 'oven'
  // Furniture - Bedroom (Brown family)
  | 'bed_single'
  | 'bed_double'
  | 'bed_queen'
  | 'bed_king'
  | 'wardrobe'
  | 'bedside_table'
  | 'dresser'
  // Furniture - Living (Green family)
  | 'sofa'
  | 'sofa_sectional'
  | 'armchair'
  | 'coffee_table'
  | 'tv_unit'
  | 'bookshelf'
  | 'dining_table'
  | 'dining_chair'
  // Laundry (Purple family)
  | 'washing_machine'
  | 'dryer'
  | 'laundry_tub'
  | 'laundry_bench'
  // Utilities
  | 'stairs'
  | 'fireplace'
  | 'balcony_railing'
  | 'deck';

export type RoomType =
  | 'room_living'
  | 'room_bedroom'
  | 'room_bathroom'
  | 'room_kitchen'
  | 'room_garage'
  | 'room_outdoor'
  | 'hallway'
  | 'laundry'
  | 'dining'
  | 'study'
  | 'unknown';

export interface ElementGeometry {
  type: 'polygon' | 'rectangle' | 'line';
  coordinates?: number[][]; // For polygon: [[x1, y1], [x2, y2], ...]
  x?: number; // For rectangle
  y?: number;
  width?: number;
  height?: number;
  x1?: number; // For line
  y1?: number;
  x2?: number;
  y2?: number;
}

export interface ElementProperties {
  thicknessPx?: number;
  widthM?: number;
  heightM?: number;
  opensTo?: string;
  swingDirection?: 'left' | 'right' | 'none';
}

export interface SemanticElement {
  id: string;
  type: ElementType;
  confidence: number;
  reasoning?: string;
  geometry: ElementGeometry;
  properties?: ElementProperties;
}

export interface RoomInfo {
  id: string;
  type: RoomType;
  boundaryPolygon: number[][];
  areaSqm?: number;
  name?: string;
}

export interface FloorPlanAnalysis {
  detectedScale?: string;
  pageDimensions: {
    widthPx: number;
    heightPx: number;
  };
  elements: SemanticElement[];
  rooms: RoomInfo[];
  processingNotes: string[];
}

export interface SemanticParseResult {
  pageWidth: number;
  pageHeight: number;
  elements: SemanticElement[];
  rooms: RoomInfo[];
  semanticImageBase64: string;
  /** Original floor plan image (not color-coded) for display in 3D model */
  originalImageBase64: string;
  walls: WallSegment[];
  scaleDetected: boolean;
  scaleValue: number | null;
  scaleConfidence: ScaleConfidence;
  geminiUsed: boolean;
  fallbackUsed: boolean;
  processingTimeMs: number;
  processingNotes: string[];
}

export interface SemanticGenerateRequest {
  elements: SemanticElement[];
  walls: WallSegment[];
  wallHeightMm: number;
  wallThicknessMm: number;
  scaleValue: number;
  includeCeiling: boolean;
  includeFloor: boolean;
  includeFurniture: boolean;
  includeFixtures: boolean;
}
