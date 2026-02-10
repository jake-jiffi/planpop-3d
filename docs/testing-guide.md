# Testing Guide

## Test strategy for PlanPop 3D

### Test pyramid

```
                   /\
                  /  \      E2E Tests (few)
                 /────\     - Upload → Preview → Download
                /      \    - Stripe payment flow
               /────────\   Integration Tests (some)
              /          \  - Conversion API with processor
             /────────────\ Unit Tests (many)
            /              \ - Floor plan parsing
           /                \ - Geometry detection
          /                  \ - Mesh generation
         /                    \ - File validation
```

### What to test for PlanPop 3D

| Layer | Test type | Coverage target | Examples |
|-------|-----------|-----------------|----------|
| File validation | Unit | 95%+ | MIME type, magic bytes, size limits |
| Floor plan parsing | Unit | 90%+ | PDF extraction, raster detection |
| Geometry detection | Unit | 85%+ | Wall line extraction, corner detection |
| Mesh generation | Unit | 85%+ | Extrusion math, ceiling generation |
| Zod schemas | Unit | 90%+ | Input validation, scale inputs |
| Conversion API | Integration | 80%+ | Upload → processor → database |
| Payment flow | Integration | 80%+ | Stripe webhook, credit updates |
| 3D Viewer | E2E | Key paths | Load model, rotate, download |
| Full upload flow | E2E | Key paths | Upload → preview → payment → download |

## Unit tests

### Location

Co-locate tests with source files:
```
lib/services/file-upload.ts
lib/services/file-upload.test.ts

lib/validation/floor-plan.ts
lib/validation/floor-plan.test.ts

services/processor/processing/floor_plan_parser.py
services/processor/processing/test_floor_plan_parser.py
```

### Pattern - File validation

```typescript
// lib/services/file-upload.test.ts
import { describe, it, expect } from 'vitest';
import { validateFile, validateMimeType, validateMagicBytes } from './file-upload';

describe('File Validation', () => {
  describe('validateMimeType', () => {
    it('accepts PDF files', () => {
      const file = new File([''], 'plan.pdf', { type: 'application/pdf' });
      expect(validateMimeType(file)).toBe(true);
    });

    it('accepts PNG images', () => {
      const file = new File([''], 'plan.png', { type: 'image/png' });
      expect(validateMimeType(file)).toBe(true);
    });

    it('rejects unsupported types', () => {
      const file = new File([''], 'plan.txt', { type: 'text/plain' });
      expect(validateMimeType(file)).toBe(false);
    });
  });

  describe('validateFile', () => {
    it('accepts valid floor plan PDFs', async () => {
      const validPdf = await readFixture('valid-floor-plan.pdf');
      const file = new File([validPdf], 'plan.pdf', { type: 'application/pdf' });

      const result = await validateFile(file);
      expect(result.success).toBe(true);
    });

    it('rejects files over 20MB', async () => {
      const largeData = new Uint8Array(21 * 1024 * 1024);
      const file = new File([largeData], 'huge.pdf', { type: 'application/pdf' });

      const result = await validateFile(file);
      expect(result.success).toBe(false);
      expect(result.error).toContain('File must be under 20MB');
    });

    it('rejects corrupted PDFs', async () => {
      const corruptedPdf = new File(['not a real pdf'], 'corrupt.pdf', {
        type: 'application/pdf',
      });

      const result = await validateFile(corruptedPdf);
      expect(result.success).toBe(false);
      expect(result.error).toContain('Invalid PDF');
    });
  });
});
```

### Pattern - Floor plan parsing (Python)

```python
# services/processor/processing/test_floor_plan_parser.py
import pytest
from pathlib import Path
from floor_plan_parser import parse_floor_plan, detect_plan_type, extract_walls

FIXTURES_DIR = Path(__file__).parent.parent / 'tests' / 'fixtures'

class TestFloorPlanParser:
    def test_parses_vector_pdf(self):
        """Vector PDFs from CAD should extract walls as paths"""
        pdf_path = FIXTURES_DIR / 'sample_vector_plan.pdf'
        walls, confidence = parse_floor_plan(pdf_path)

        assert len(walls) > 0
        assert confidence >= 0.8  # Vector PDFs should have high confidence

        # Verify walls form closed loops
        for wall_loop in walls:
            assert wall_loop[0] == wall_loop[-1], "Wall loops must close"

    def test_detects_raster_scanned_plans(self):
        """Scanned floor plans should be detected and processed"""
        png_path = FIXTURES_DIR / 'sample_scanned_plan.png'
        plan_type = detect_plan_type(png_path)

        assert plan_type == 'raster'

    def test_handles_low_quality_scans(self):
        """Low-contrast scans should still extract walls with lower confidence"""
        poor_scan = FIXTURES_DIR / 'poor_quality_scan.png'
        walls, confidence = parse_floor_plan(poor_scan)

        assert len(walls) > 0
        assert confidence >= 0.6  # Acceptable minimum
        assert confidence < 0.8   # Should be lower than good scans

    def test_rejects_invalid_formats(self):
        """Non-floor-plan files should fail gracefully"""
        with pytest.raises(ValueError, match="Not a floor plan"):
            parse_floor_plan(FIXTURES_DIR / 'random_image.jpg')

    def test_normalizes_coordinates(self):
        """All walls should be normalized to consistent coordinate system"""
        walls, _ = parse_floor_plan(FIXTURES_DIR / 'sample_vector_plan.pdf')

        for wall_loop in walls:
            for x, y in wall_loop:
                assert 0 <= x <= 1000  # Normalized to 0-1000 range
                assert 0 <= y <= 1000
```

### Pattern - Geometry and mesh generation

```typescript
// lib/services/geometry.test.ts
import { describe, it, expect } from 'vitest';
import { generateMesh, calculateWallArea } from './geometry';

describe('Mesh Generation', () => {
  it('generates mesh from simple rectangular floor plan', () => {
    const walls = [
      [[0, 0], [1000, 0], [1000, 1000], [0, 1000], [0, 0]], // Rectangle
    ];

    const mesh = generateMesh(
      walls,
      heightMm: 2400,
      thicknessMm: 110
    );

    expect(mesh.geometry).toBeDefined();
    expect(mesh.geometry.vertices.length).toBeGreaterThan(0);
  });

  it('extrudes walls to correct height', () => {
    const walls = [[[0, 0], [1000, 0], [1000, 1000], [0, 1000], [0, 0]]];
    const heightMm = 3000;

    const mesh = generateMesh(walls, { heightMm, thicknessMm: 110 });

    // Check that mesh extends to the correct height
    const maxY = Math.max(...mesh.geometry.vertices.map(v => v.y));
    expect(maxY).toBeCloseTo(heightMm, -1);
  });

  it('includes ceiling when enabled', () => {
    const walls = [[[0, 0], [1000, 0], [1000, 1000], [0, 1000], [0, 0]]];

    const meshWithCeiling = generateMesh(walls, {
      heightMm: 2400,
      includeCeiling: true,
    });
    const meshWithoutCeiling = generateMesh(walls, {
      heightMm: 2400,
      includeCeiling: false,
    });

    expect(meshWithCeiling.geometry.faces.length)
      .toBeGreaterThan(meshWithoutCeiling.geometry.faces.length);
  });

  it('handles L-shaped rooms', () => {
    const lShapedRoom = [
      [[0, 0], [500, 0], [500, 500], [1000, 500], [1000, 1000],
       [0, 1000], [0, 0]]
    ];

    const mesh = generateMesh(lShapedRoom, { heightMm: 2400, thicknessMm: 110 });

    expect(mesh.geometry).toBeDefined();
    expect(mesh.geometry.vertices.length).toBeGreaterThan(0);
  });

  it('calculates wall area correctly', () => {
    const walls = [
      [[0, 0], [1000, 0], [1000, 1000], [0, 1000], [0, 0]], // 4x4 metre room
    ];

    const area = calculateWallArea(walls);

    // Perimeter = 4000, height = 2400mm, includes door/window gaps
    expect(area).toBeCloseTo(9600000, -5); // ~9.6 square metres
  });
});
```

## Integration tests

### Database tests - Project management

```typescript
// lib/db/projects.test.ts
import { describe, it, expect, beforeAll, afterAll } from 'vitest';
import { db } from '@/lib/db/client';
import { projects, userCredits } from '@/lib/db/schema';
import { eq, and } from 'drizzle-orm';
import {
  createProject,
  updateProjectStatus,
  getProjectWithOutputs,
} from './projects';

describe('ProjectService', () => {
  const testUserId = 'test-user-' + Date.now();
  const testProjectId = 'test-project-' + Date.now();

  afterAll(async () => {
    // Clean up test data
    await db.delete(projects).where(eq(projects.userId, testUserId));
  });

  it('creates project with default configuration', async () => {
    const project = await createProject({
      id: testProjectId,
      userId: testUserId,
      name: 'Test Floor Plan',
      wallHeightMm: 2400,
      wallThicknessMm: 110,
    });

    expect(project.id).toBe(testProjectId);
    expect(project.status).toBe('pending');
    expect(project.wallHeightMm).toBe(2400);
  });

  it('updates project status to completed with output paths', async () => {
    const updated = await updateProjectStatus(testProjectId, {
      status: 'completed',
      outputGlb: 's3://bucket/outputs/model.glb',
      outputObj: 's3://bucket/outputs/model.obj',
      scaleConfidence: 0.85,
    });

    expect(updated.status).toBe('completed');
    expect(updated.outputGlb).toBe('s3://bucket/outputs/model.glb');
  });

  it('retrieves project with all outputs', async () => {
    const project = await getProjectWithOutputs(testProjectId);

    expect(project).toBeDefined();
    expect(project?.outputGlb).toBe('s3://bucket/outputs/model.glb');
  });

  it('handles concurrent project updates safely', async () => {
    const promises = Array(5).fill(null).map((_, i) =>
      updateProjectStatus(testProjectId, {
        status: 'processing',
        processingProgress: 20 + i * 10,
      })
    );

    const results = await Promise.all(promises);
    expect(results.length).toBe(5);
  });
});
```

## Test commands

```bash
# Run all unit/integration tests
npm test

# Run tests in watch mode
npm run test:watch

# Run E2E tests (headless)
npm run test:e2e

# Run E2E tests with UI
npm run test:e2e:ui

# Run specific test file
npx vitest run lib/services/file-upload.test.ts

# Run with coverage
npx vitest run --coverage

# Run Python processor tests
cd services/processor && pytest tests/ -v
```

## Test best practices for PlanPop 3D

1. **Always clean up test projects** - Delete created projects in afterEach
2. **Use unique IDs** - Prevents conflicts when tests run in parallel
3. **Test the conversion pipeline end-to-end** - At least one test per plan type
4. **Verify output files exist** - Check GLB/OBJ generation
5. **Test confidence levels** - Ensure confidence scores match input quality
6. **Test payment idempotency** - Process same payment twice, verify it's safe
7. **Never test with real credentials** - Use Stripe test keys, mock Supabase
8. **Timeout longer for E2E** - Processor takes up to 30 seconds
