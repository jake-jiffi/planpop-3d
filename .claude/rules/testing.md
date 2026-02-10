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

### Integration tests - Conversion API with processor

```typescript
// app/api/convert/route.test.ts
import { describe, it, expect, beforeAll, afterAll, vi } from 'vitest';
import { POST } from './route';
import { db } from '@/lib/db/client';
import { projects } from '@/lib/db/schema';

// Mock Inngest (external job queue)
vi.mock('@/lib/providers/inngest', () => ({
  inngest: {
    send: vi.fn(),
  },
}));

describe('POST /api/convert', () => {
  const testUserId = 'test-user-' + Date.now();
  const testProjectId = 'test-project-' + Date.now();

  beforeAll(async () => {
    // Create test project
    await db.insert(projects).values({
      id: testProjectId,
      userId: testUserId,
      name: 'Test Plan',
      floorPlanPath: 'uploads/test/plan.pdf',
      status: 'uploaded',
      wallHeightMm: 2400,
      wallThicknessMm: 110,
      createdAt: new Date(),
      updatedAt: new Date(),
    });
  });

  afterAll(async () => {
    // Clean up
    await db.delete(projects).where(eq(projects.id, testProjectId));
  });

  it('triggers conversion for valid project', async () => {
    const session = { user: { id: testUserId } };
    vi.mock('@/lib/auth/server', () => ({
      getSession: vi.fn(() => session),
    }));

    const request = new Request('http://localhost/api/convert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ projectId: testProjectId }),
    });

    const response = await POST(request);
    expect(response.status).toBe(200);

    const data = await response.json();
    expect(data.success).toBe(true);
    expect(data.status).toBe('processing');
  });

  it('rejects conversion for non-existent project', async () => {
    const request = new Request('http://localhost/api/convert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ projectId: 'non-existent' }),
    });

    const response = await POST(request);
    expect(response.status).toBe(404);
  });

  it('prevents unauthorized access to other users projects', async () => {
    const otherUserId = 'other-user-' + Date.now();

    const request = new Request('http://localhost/api/convert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ projectId: testProjectId }),
    });

    // Mock session with different user
    vi.mock('@/lib/auth/server', () => ({
      getSession: vi.fn(() => ({ user: { id: otherUserId } })),
    }));

    const response = await POST(request);
    expect(response.status).toBe(404); // Don't reveal existence
  });
});
```

### API route tests - File upload

```typescript
// app/api/upload/route.test.ts
import { describe, it, expect, vi } from 'vitest';
import { POST } from './route';

vi.mock('@/lib/auth/server', () => ({
  getSession: vi.fn(() => ({ user: { id: 'test-user' } })),
}));

vi.mock('@/lib/services/file-upload', () => ({
  validateFile: vi.fn(async (file) => {
    if (file.size > 20 * 1024 * 1024) {
      return { success: false, error: 'File too large' };
    }
    if (!['application/pdf', 'image/png', 'image/jpeg'].includes(file.type)) {
      return { success: false, error: 'Invalid file type' };
    }
    return { success: true };
  }),
  uploadFileToStorage: vi.fn(async () => 'uploads/test/plan.pdf'),
}));

describe('POST /api/upload', () => {
  it('accepts valid PDF floor plans', async () => {
    const pdfContent = Buffer.from('%PDF-1.4\n'); // Minimal valid PDF
    const file = new File([pdfContent], 'floor-plan.pdf', { type: 'application/pdf' });

    const formData = new FormData();
    formData.append('file', file);
    formData.append('projectId', 'test-project');

    const request = new Request('http://localhost/api/upload', {
      method: 'POST',
      body: formData,
    });

    const response = await POST(request);
    expect(response.status).toBe(200);

    const data = await response.json();
    expect(data.success).toBe(true);
  });

  it('rejects files over 20MB', async () => {
    const largeContent = new Uint8Array(21 * 1024 * 1024);
    const file = new File([largeContent], 'huge.pdf', { type: 'application/pdf' });

    const formData = new FormData();
    formData.append('file', file);
    formData.append('projectId', 'test-project');

    const request = new Request('http://localhost/api/upload', {
      method: 'POST',
      body: formData,
    });

    const response = await POST(request);
    expect(response.status).toBe(400);
  });

  it('rejects unsupported file types', async () => {
    const file = new File(['data'], 'document.txt', { type: 'text/plain' });

    const formData = new FormData();
    formData.append('file', file);
    formData.append('projectId', 'test-project');

    const request = new Request('http://localhost/api/upload', {
      method: 'POST',
      body: formData,
    });

    const response = await POST(request);
    expect(response.status).toBe(400);
  });

  it('requires authentication', async () => {
    vi.mock('@/lib/auth/server', () => ({
      getSession: vi.fn(() => null),
    }));

    const file = new File(['%PDF-1.4'], 'plan.pdf', { type: 'application/pdf' });
    const formData = new FormData();
    formData.append('file', file);

    const request = new Request('http://localhost/api/upload', {
      method: 'POST',
      body: formData,
    });

    const response = await POST(request);
    expect(response.status).toBe(401);
  });
});
```

### Integration tests - Stripe payment webhook

```typescript
// app/api/webhook/stripe/route.test.ts
import { describe, it, expect, vi } from 'vitest';
import { POST } from './route';
import { db } from '@/lib/db/client';
import { userCredits } from '@/lib/db/schema';

vi.mock('stripe', () => ({
  Stripe: class {
    webhooks = {
      constructEvent: vi.fn(),
    };
  },
}));

describe('POST /api/webhook/stripe', () => {
  it('processes payment_intent.succeeded event', async () => {
    const event = {
      type: 'payment_intent.succeeded',
      data: {
        object: {
          id: 'pi_test',
          metadata: {
            userId: 'test-user',
            creditCount: '10',
          },
        },
      },
    };

    const request = new Request('http://localhost/api/webhook/stripe', {
      method: 'POST',
      headers: {
        'stripe-signature': 'test-sig',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(event),
    });

    const response = await POST(request);
    expect(response.status).toBe(200);
  });

  it('rejects webhook with invalid signature', async () => {
    const request = new Request('http://localhost/api/webhook/stripe', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({}),
    });

    const response = await POST(request);
    expect(response.status).toBe(400);
  });

  it('handles idempotency - same event twice', async () => {
    const eventId = 'evt_test_' + Date.now();
    const event = {
      id: eventId,
      type: 'payment_intent.succeeded',
      data: {
        object: {
          metadata: { userId: 'test-user', creditCount: '10' },
        },
      },
    };

    const request1 = new Request('http://localhost/api/webhook/stripe', {
      method: 'POST',
      body: JSON.stringify(event),
    });

    const request2 = new Request('http://localhost/api/webhook/stripe', {
      method: 'POST',
      body: JSON.stringify(event),
    });

    const response1 = await POST(request1);
    const response2 = await POST(request2);

    expect(response1.status).toBe(200);
    expect(response2.status).toBe(200);

    // Credits should only be added once
    const credits = await db.query.userCredits.findFirst({
      where: eq(userCredits.userId, 'test-user'),
    });
    expect(credits?.balance).toBe(10);
  });
});
```

## E2E tests

### Setup

```typescript
// tests/e2e/upload-and-view.spec.ts
import { test, expect } from '@playwright/test';

test.describe('Floor plan upload and 3D view', () => {
  test('user can upload floor plan and see 3D preview', async ({ page }) => {
    await page.goto('/');

    // Navigate to upload
    await page.click('button:has-text("Upload Plan")');
    await expect(page).toHaveURL(/\/upload/);

    // Create project form
    await page.fill('input[name="projectName"]', 'My Kitchen Renovation');
    await page.fill('input[name="wallHeight"]', '2400');

    // Upload file
    const uploadInput = page.locator('input[type="file"]');
    await uploadInput.setInputFiles('tests/fixtures/kitchen-plan.pdf');

    // Wait for preview
    await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });

    // Verify 3D model loaded
    const viewer = page.locator('[data-testid="model-viewer"]');
    await expect(viewer).toBeVisible();
  });

  test('@smoke can rotate 3D model', async ({ page }) => {
    await page.goto('/project/test-project-id');

    // Wait for model to load
    await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });

    // Click and drag to rotate
    const canvas = page.locator('canvas');
    await canvas.dragTo(canvas, {
      sourcePosition: { x: 200, y: 200 },
      targetPosition: { x: 400, y: 200 },
    });

    // Model should still be visible (rotation worked)
    await expect(canvas).toBeVisible();
  });

  test('@smoke can download model', async ({ page, context }) => {
    await page.goto('/project/test-project-id');

    // Wait for model to load
    await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });

    // Click download button
    const downloadPromise = context.waitForEvent('download');
    await page.click('button:has-text("Download GLB")');

    const download = await downloadPromise;
    expect(download.suggestedFilename()).toContain('.glb');
  });
});
```

### Payment flow test

```typescript
// tests/e2e/payment-flow.spec.ts
import { test, expect } from '@playwright/test';

test('user can purchase credits and download model', async ({ page }) => {
  // Login
  await page.goto('/login');
  await page.fill('input[name="email"]', 'dave@example.com');
  await page.fill('input[name="password"]', 'password123');
  await page.click('button:has-text("Sign In")');

  // Create project and upload
  await page.goto('/upload');
  await page.fill('input[name="projectName"]', 'Test Project');
  const uploadInput = page.locator('input[type="file"]');
  await uploadInput.setInputFiles('tests/fixtures/floor-plan.pdf');

  // Wait for preview
  await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });

  // Try to download (should prompt for payment)
  await page.click('button:has-text("Download")');

  // Should redirect to Stripe checkout
  await expect(page).toHaveURL(/stripe\.com|checkout/i);

  // Note: Don't actually complete payment in tests - use test mode
  // In real tests, use Stripe test card: 4242 4242 4242 4242
});
```

### Smoke tests

Run before every release:
```bash
npx playwright test --grep "@smoke"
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

## Mocking

### Mock external services

```typescript
vi.mock('@/lib/providers/inngest', () => ({
  inngest: {
    send: vi.fn(async () => ({ ids: ['mock-id'] })),
  },
}));

vi.mock('@/lib/providers/stripe', () => ({
  stripe: {
    checkout: {
      sessions: {
        create: vi.fn(async () => ({ id: 'cs_test_mock' })),
      },
    },
  },
}));
```

### Mock Supabase storage

```typescript
vi.mock('@/lib/providers/supabase', () => ({
  supabase: {
    storage: {
      from: vi.fn(() => ({
        upload: vi.fn(async () => ({ data: { path: 'uploads/test/file.pdf' } })),
        download: vi.fn(async () => ({ data: new File([''], 'file.pdf') })),
        createSignedUrl: vi.fn(async () => ({ data: { signedUrl: 'https://...' } })),
      })),
    },
  },
}));
```

### Mock Python processor API

```typescript
vi.mock('@/lib/providers/processor', () => ({
  processorApi: {
    convert: vi.fn(async () => ({
      status: 'completed',
      glbPath: 's3://bucket/outputs/model.glb',
      objPath: 's3://bucket/outputs/model.obj',
    })),
  },
}));
```

## Test data and fixtures

### Fixture structure

```
tests/
├── fixtures/
│   ├── floor-plans/
│   │   ├── simple-rectangle.pdf        # Basic room
│   │   ├── l-shaped-room.pdf           # Complex geometry
│   │   ├── multi-room.pdf              # Multiple spaces
│   │   ├── scanned-plan.png            # Raster example
│   │   └── poor-quality-scan.png       # Low contrast
│   ├── models/
│   │   ├── expected-rectangle.glb      # Known good output
│   │   └── expected-l-shape.glb
│   └── data.ts                         # Factories
└── e2e/
    └── *.spec.ts
```

### Factory pattern for test data

```typescript
// tests/fixtures/data.ts
import { faker } from '@faker-js/faker';

export function createTestUser(overrides = {}) {
  return {
    id: faker.datatype.uuid(),
    email: faker.internet.email(),
    createdAt: new Date(),
    ...overrides,
  };
}

export function createTestProject(overrides = {}) {
  return {
    id: faker.datatype.uuid(),
    userId: faker.datatype.uuid(),
    name: faker.hacker.phrase(),
    wallHeightMm: 2400,
    wallThicknessMm: 110,
    floorPlanPath: 'uploads/test/plan.pdf',
    status: 'completed' as const,
    createdAt: new Date(),
    ...overrides,
  };
}

export async function readFixture(filename: string): Promise<Buffer> {
  return fs.readFileSync(
    path.join(__dirname, 'floor-plans', filename)
  );
}
```

### Usage in tests

```typescript
import { createTestProject, readFixture } from '@/tests/fixtures/data';

describe('Project tests', () => {
  it('converts floor plan', async () => {
    const project = createTestProject({
      name: 'Kitchen renovation',
    });

    const floorPlan = await readFixture('simple-rectangle.pdf');

    const result = await convertFloorPlan(project.id, floorPlan);
    expect(result.success).toBe(true);
  });
});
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
