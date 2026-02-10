import { z } from 'zod';
import { MAX_FILE_SIZE_BYTES, WALL_HEIGHT_PRESETS, WALL_THICKNESS_PRESETS } from '@planpop/shared/constants';

export const uploadSchema = z.object({
  fileName: z.string().min(1),
  fileSize: z.number().max(MAX_FILE_SIZE_BYTES, 'File must be under 20MB'),
  fileType: z.enum(['application/pdf', 'image/png', 'image/jpeg', 'image/webp']),
});

export const projectSettingsSchema = z.object({
  wallHeightMm: z.number().refine(
    (v): v is 2400 | 2700 | 3000 => (WALL_HEIGHT_PRESETS as readonly number[]).includes(v),
    'Invalid wall height preset'
  ).default(2400),
  wallThicknessMm: z.number().refine(
    (v): v is 90 | 110 | 140 => (WALL_THICKNESS_PRESETS as readonly number[]).includes(v),
    'Invalid wall thickness preset'
  ).default(110),
  includeCeiling: z.boolean().default(true),
});

export const scaleInputSchema = z.object({
  projectId: z.string().uuid(),
  scaleValue: z.number().positive('Scale value must be positive'),
  scaleUnit: z.enum(['mm', 'm']).default('mm'),
});

export const convertRequestSchema = z.object({
  projectId: z.string().uuid(),
});
