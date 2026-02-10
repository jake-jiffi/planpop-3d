export const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024; // 20MB

export const ALLOWED_FILE_TYPES = ['application/pdf', 'image/png', 'image/jpeg', 'image/webp'] as const;

export const ALLOWED_EXTENSIONS = ['.pdf', '.png', '.jpg', '.jpeg', '.webp'] as const;

export const DEFAULT_WALL_HEIGHT_MM = 2400;
export const DEFAULT_WALL_THICKNESS_MM = 110;
export const DEFAULT_INCLUDE_CEILING = false;
export const DEFAULT_SCALE_UNIT = 'mm';

export const WALL_HEIGHT_PRESETS = [2400, 2700, 3000] as const;
export const WALL_THICKNESS_PRESETS = [90, 110, 140] as const;

export const HUMAN_REFERENCE_HEIGHT_M = 1.8;

export const FILE_RETENTION_DAYS = 30;

export const STORAGE_BUCKETS = {
  UPLOADS: 'uploads',
  MODELS: 'models',
} as const;

export const CREDIT_PACKS = [
  { amount: 1, priceCents: 999, label: 'Single Conversion' },
  { amount: 10, priceCents: 7990, label: '10 Pack' },
  { amount: 25, priceCents: 17490, label: '25 Pack' },
  { amount: 100, priceCents: 59900, label: '100 Pack' },
] as const;
