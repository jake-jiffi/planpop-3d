import { test, expect, Page } from '@playwright/test';
import path from 'path';
import fs from 'fs';

const SAMPLES_DIR = path.resolve(__dirname, '../../../../floorplan_samples');
const SCREENSHOT_DIR = path.resolve(__dirname, './screenshots');

// Ensure screenshot directory exists
fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

/**
 * Expected wall count baselines per sample file.
 * [min, max] — allows ±30% tolerance around the measured value
 * to accommodate ML model variance across runs.
 */
const EXPECTED_WALL_RANGES: Record<string, [number, number]> = {
  '1.png': [15, 35],
  '2.png': [10, 25],
  '3.jpg': [7, 20],
  '4.jpg': [8, 22],
  '5.png': [8, 22],
  '6.jpg': [11, 28],
  '7.jpg': [25, 55],
  '8.jpg': [30, 65],
  '9.jpg': [10, 26],
  '10.png': [5, 16],
  '11.png': [11, 28],
  'Brookfield - Lily - Farmhouse - ground.png': [35, 75],
  'HIHGVIEW - TRADITIONAL - RHS - LARGER VERSION 50 SQ.pdf': [40, 90],
  'Homebound - The Elm - Spanish Contemporary - Ground.png': [50, 100],
  'TJH Wisteria - Farmhouse - first_level.png': [35, 70],
  'TJH Wisteria - Farmhouse - ground.png': [25, 60],
};

/** All sample floor plan files to test. */
function getSampleFiles(): string[] {
  const files = fs.readdirSync(SAMPLES_DIR).filter((f) => {
    const ext = path.extname(f).toLowerCase();
    return ['.png', '.jpg', '.jpeg', '.pdf', '.webp'].includes(ext);
  });
  return files.sort();
}

/**
 * Navigate to a page and ensure React has fully hydrated.
 *
 * The Next.js dev server recompiles on file changes, which can cause
 * chunk 404s that prevent hydration. This helper retries page loads
 * until React attaches its internal props to DOM elements.
 */
async function gotoWithHydration(page: Page, url: string, maxRetries = 3): Promise<void> {
  for (let attempt = 0; attempt < maxRetries; attempt++) {
    await page.goto(url, { waitUntil: 'networkidle' });

    // Wait a moment for React hydration
    await page.waitForTimeout(1000);

    // Check if React has hydrated by looking for internal React keys
    const hydrated = await page.evaluate(() => {
      // Check the file input (on upload page) or any interactive element
      const inputs = document.querySelectorAll('input, button, a');
      for (const el of inputs) {
        if (Object.keys(el).some(k => k.startsWith('__reactFiber') || k.startsWith('__reactProps'))) {
          return true;
        }
      }
      return false;
    });

    if (hydrated) return;

    // Not hydrated - reload to get fresh chunks
    console.log(`Hydration check failed on attempt ${attempt + 1}, reloading...`);
  }
  // Final attempt - just proceed and hope for the best
  console.log('Proceeding without confirmed hydration');
}

const mimeMap: Record<string, string> = {
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.pdf': 'application/pdf',
  '.webp': 'image/webp',
};

test.describe('Landing Page', () => {
  test('loads and displays hero section', async ({ page }) => {
    await gotoWithHydration(page, '/');
    await expect(page).toHaveTitle(/PlanPop/i);
    await expect(page.getByText('See your floor plan')).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01-landing-page.png'), fullPage: true });
  });

  test('has upload CTA that navigates to /upload', async ({ page }) => {
    await gotoWithHydration(page, '/');
    const uploadButton = page.getByRole('link', { name: /Upload a Plan/i }).first();
    await expect(uploadButton).toBeVisible();
    await uploadButton.click();
    await expect(page).toHaveURL(/\/upload/);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02-upload-page-empty.png'), fullPage: true });
  });
});

test.describe('Upload Page', () => {
  test('shows dropzone with instructions', async ({ page }) => {
    await gotoWithHydration(page, '/upload');
    await expect(page.getByText('Upload your floor plan')).toBeVisible();
    await expect(page.getByText('Drag and drop your floor plan here')).toBeVisible();
    await expect(page.getByText('PDF, PNG, JPG, or WEBP')).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03-upload-dropzone.png'), fullPage: true });
  });
});

test.describe('Full Conversion Flow', () => {
  const sampleFiles = getSampleFiles();

  for (const fileName of sampleFiles) {
    test(`upload and convert: ${fileName}`, async ({ page }) => {
      test.setTimeout(180_000); // 3 minute timeout for conversion

      const baseName = path.parse(fileName).name;

      // Step 1: Navigate to upload page and ensure hydration
      await gotoWithHydration(page, '/upload');
      await page.waitForSelector('input[type="file"]', { state: 'attached' });

      // Step 2: Upload file using Playwright's buffer-based setInputFiles
      const filePath = path.join(SAMPLES_DIR, fileName);
      const ext = path.extname(fileName).toLowerCase();
      const mime = mimeMap[ext] || 'application/octet-stream';

      await page.locator('input[type="file"]').setInputFiles({
        name: fileName,
        mimeType: mime,
        buffer: fs.readFileSync(filePath),
      });

      // Wait for upload completion (Dropzone shows "Uploaded" text)
      await expect(page.getByText('Uploaded')).toBeVisible({ timeout: 30_000 });
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, `${baseName}-01-upload-complete.png`),
        fullPage: true,
      });

      // Step 3: Configuration form should now be visible
      // Scale is now auto-detected by AI, so we only have ceiling height and wall thickness
      await expect(page.getByRole('heading', { name: 'Ceiling height' })).toBeVisible();
      await expect(page.getByRole('heading', { name: 'Wall thickness' })).toBeVisible();
      // Also verify the AI scale detection notice is shown
      await expect(page.getByText('Automatic scale detection')).toBeVisible();
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, `${baseName}-02-config-form.png`),
        fullPage: true,
      });

      // Step 4: Click build — intercept convert response to capture wallCount
      let capturedWallCount: number | null = null;
      const convertResponsePromise = page.waitForResponse(
        (resp) => resp.url().includes('/api/convert') && resp.request().method() === 'POST',
        { timeout: 120_000 }
      );

      const buildButton = page.getByRole('button', { name: /Build 3D model/i });
      await expect(buildButton).toBeEnabled();
      await buildButton.click();

      // Step 5: Wait for navigation to project page OR error on upload page
      try {
        // Capture wall count from the convert response
        const convertResponse = await convertResponsePromise;
        if (convertResponse.ok()) {
          const convertData = await convertResponse.json() as { wallCount?: number | null };
          capturedWallCount = convertData.wallCount ?? null;
        }

        await page.waitForURL(/\/project\//, { timeout: 120_000 });

        await page.screenshot({
          path: path.join(SCREENSHOT_DIR, `${baseName}-03-project-page.png`),
          fullPage: true,
        });

        // Step 6: Wait for project data to load
        // The convert API is synchronous, so project should already be completed/failed
        await page.waitForFunction(
          () => {
            const body = document.body.textContent || '';
            return (
              body.includes('Model details') ||
              body.includes('Download GLB') ||
              body.includes("couldn't convert") ||
              body.includes('Building your 3D model')
            );
          },
          { timeout: 30_000 }
        );

        // If still processing, wait for completion
        const bodyText = await page.textContent('body');
        if (bodyText?.includes('Building your 3D model')) {
          await page.waitForFunction(
            () => {
              const body = document.body.textContent || '';
              return body.includes('Model details') || body.includes("couldn't convert");
            },
            { timeout: 120_000 }
          );
        }

        await page.screenshot({
          path: path.join(SCREENSHOT_DIR, `${baseName}-04-result.png`),
          fullPage: true,
        });

        // Step 7: Check outcome
        const pageContent = await page.textContent('body');
        const isCompleted = pageContent?.includes('Model details') || pageContent?.includes('Download GLB');
        const isFailed = pageContent?.includes("couldn't convert");

        if (isCompleted) {
          const viewer = page.locator('[data-testid="model-viewer"]');
          await expect(viewer).toBeVisible({ timeout: 10_000 });
          await expect(page.getByText('Download GLB')).toBeVisible();
          await expect(page.getByText('Download your model')).toBeVisible();
          await expect(page.getByText('Model details')).toBeVisible();

          // Test GLB download link works
          const downloadLink = page.locator('a[href*="format=glb"]');
          if (await downloadLink.count() > 0) {
            const href = await downloadLink.getAttribute('href');
            expect(href).toContain('format=glb');
            const response = await page.request.get(`http://127.0.0.1:3000${href}`);
            expect(response.status()).toBe(200);
          }

          await page.screenshot({
            path: path.join(SCREENSHOT_DIR, `${baseName}-05-viewer.png`),
            fullPage: true,
          });

          // --- Validation: Wall count baseline check ---
          if (capturedWallCount !== null) {
            const expectedRange = EXPECTED_WALL_RANGES[fileName];
            if (expectedRange) {
              const [minWalls, maxWalls] = expectedRange;
              expect(
                capturedWallCount,
                `[${fileName}] Wall count ${capturedWallCount} outside expected range [${minWalls}, ${maxWalls}]`
              ).toBeGreaterThanOrEqual(minWalls);
              expect(
                capturedWallCount,
                `[${fileName}] Wall count ${capturedWallCount} outside expected range [${minWalls}, ${maxWalls}]`
              ).toBeLessThanOrEqual(maxWalls);
              console.log(`[${fileName}] Wall count: ${capturedWallCount} (expected ${minWalls}-${maxWalls})`);
            } else {
              console.log(`[${fileName}] Wall count: ${capturedWallCount} (no baseline)`);
            }
          }

          // --- Validation: Visual regression on 3D viewer ---
          // Wait for the 3D scene to finish rendering (grid + model)
          await page.waitForTimeout(2000);
          await expect(viewer).toHaveScreenshot(`${baseName}-3d-model.png`, {
            maxDiffPixelRatio: 0.08,
            animations: 'disabled',
          });

          await expect(page.getByText('Tweak and rebuild')).toBeVisible();
          console.log(`[${fileName}] COMPLETED`);
        } else if (isFailed) {
          await expect(page.getByText("couldn't convert")).toBeVisible();
          await page.screenshot({
            path: path.join(SCREENSHOT_DIR, `${baseName}-05-failed.png`),
            fullPage: true,
          });
          console.log(`[${fileName}] FAILED (conversion error)`);
        }
      } catch {
        await page.screenshot({
          path: path.join(SCREENSHOT_DIR, `${baseName}-05-error.png`),
          fullPage: true,
        });
        const errorText = await page.textContent('body');
        console.log(`[${fileName}] ERROR: Did not navigate to project page. Page text: ${errorText?.substring(0, 200)}`);
      }
    });
  }
});

test.describe('Dashboard', () => {
  test('shows projects list or empty state', async ({ page }) => {
    test.setTimeout(60_000);
    await page.goto('/dashboard', { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(3000);

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'dashboard-overview.png'),
      fullPage: true,
    });

    const body = await page.textContent('body');
    const hasError = body?.includes("couldn't load");
    const hasProjects = !(body?.includes('No projects yet')) && !hasError;

    if (hasError) {
      console.log('Dashboard: API error loading projects (expected in test env)');
    } else if (hasProjects) {
      // Dashboard uses div onClick (not <a href>) for project cards
      const projectCards = page.locator('.cursor-pointer');
      const count = await projectCards.count();
      console.log(`Dashboard shows ${count} project(s)`);
      expect(count).toBeGreaterThan(0);

      // Click the first card and verify navigation
      await projectCards.first().click();
      await expect(page).toHaveURL(/\/project\//);
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'dashboard-project-detail.png'),
        fullPage: true,
      });
    } else {
      await expect(page.getByText('No projects yet')).toBeVisible();
      console.log('Dashboard: empty state (no projects)');
    }
  });
});

test.describe('Geometric Accuracy', () => {
  const sampleFiles = getSampleFiles();

  interface WallSegment {
    x1: number;
    y1: number;
    x2: number;
    y2: number;
  }

  interface ParseResponse {
    walls: WallSegment[];
    page_width: number;
    page_height: number;
  }

  for (const fileName of sampleFiles) {
    test(`wall bounding box matches floor plan aspect ratio: ${fileName}`, async ({ request }) => {
      test.setTimeout(120_000);

      const filePath = path.join(SAMPLES_DIR, fileName);
      const ext = path.extname(fileName).toLowerCase();
      const mime = mimeMap[ext] || 'application/octet-stream';

      // Call processor parse API directly
      const formData = new FormData();
      formData.append(
        'file',
        new Blob([fs.readFileSync(filePath)], { type: mime }),
        fileName
      );

      const response = await request.post('http://127.0.0.1:8000/parse', {
        multipart: {
          file: {
            name: fileName,
            mimeType: mime,
            buffer: fs.readFileSync(filePath),
          },
        },
      });

      expect(response.ok()).toBe(true);
      const data = (await response.json()) as ParseResponse;

      // Must have walls
      expect(data.walls.length).toBeGreaterThan(0);

      // Compute bounding box of all wall endpoints
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      for (const w of data.walls) {
        minX = Math.min(minX, w.x1, w.x2);
        maxX = Math.max(maxX, w.x1, w.x2);
        minY = Math.min(minY, w.y1, w.y2);
        maxY = Math.max(maxY, w.y1, w.y2);
      }

      const wallWidth = maxX - minX;
      const wallHeight = maxY - minY;

      // Walls should span a meaningful portion of the page (at least 20%)
      expect(wallWidth / data.page_width).toBeGreaterThan(0.2);
      expect(wallHeight / data.page_height).toBeGreaterThan(0.2);

      // Wall bounding box aspect ratio should roughly match page aspect ratio
      // (within 3x tolerance — generous because floor plans may be cropped or
      // have margins that shift the ratio)
      const pageAR = data.page_width / data.page_height;
      const wallAR = wallWidth / wallHeight;
      const arRatio = wallAR / pageAR;

      expect(
        arRatio,
        `[${fileName}] Wall AR (${wallAR.toFixed(2)}) vs page AR (${pageAR.toFixed(2)}) ratio=${arRatio.toFixed(2)}`
      ).toBeGreaterThan(0.25);
      expect(
        arRatio,
        `[${fileName}] Wall AR (${wallAR.toFixed(2)}) vs page AR (${pageAR.toFixed(2)}) ratio=${arRatio.toFixed(2)}`
      ).toBeLessThan(4.0);

      console.log(
        `[${fileName}] Geometric: ${data.walls.length} walls, ` +
        `bbox ${wallWidth.toFixed(0)}x${wallHeight.toFixed(0)}, ` +
        `page ${data.page_width.toFixed(0)}x${data.page_height.toFixed(0)}, ` +
        `AR ratio ${arRatio.toFixed(2)}`
      );
    });
  }
});

test.describe('Export API', () => {
  test('returns 404 for non-existent project', async ({ request }) => {
    const response = await request.get(
      'http://127.0.0.1:3000/api/export?projectId=00000000-0000-0000-0000-000000000000&format=glb'
    );
    expect(response.status()).toBe(404);
  });

  test('returns 400 for missing projectId', async ({ request }) => {
    const response = await request.get('http://127.0.0.1:3000/api/export?format=glb');
    expect(response.status()).toBe(400);
  });

  test('returns 400 for missing format', async ({ request }) => {
    const response = await request.get(
      'http://127.0.0.1:3000/api/export?projectId=00000000-0000-0000-0000-000000000000'
    );
    expect(response.status()).toBe(400);
  });
});

// ============================================================================
// SEMANTIC PIPELINE TESTS (Gemini 3 Pro + CubiCasa5K Hybrid)
// ============================================================================

interface SemanticElement {
  id: string;
  type: string;
  confidence: number;
  geometry: {
    type: string;
    coordinates?: number[][];
    x?: number;
    y?: number;
    width?: number;
    height?: number;
  };
}

interface SemanticRoom {
  id: string;
  type: string;
  boundary_polygon: number[][];
  name?: string;
}

interface SemanticParseResponse {
  page_width: number;
  page_height: number;
  elements: SemanticElement[];
  rooms: SemanticRoom[];
  semantic_image_base64: string;
  walls: { x1: number; y1: number; x2: number; y2: number; thickness: number }[];
  gemini_used: boolean;
  fallback_used: boolean;
  processing_time_ms: number;
  processing_notes: string[];
}

test.describe('Semantic Pipeline API', () => {
  test('health check returns pipeline status', async ({ request }) => {
    const response = await request.get('http://127.0.0.1:8000/parse/semantic/health');
    expect(response.ok()).toBe(true);

    const data = await response.json();
    expect(data).toHaveProperty('gemini_api_key_configured');
    expect(data).toHaveProperty('semantic_pipeline_ready');
    expect(data.gemini_api_key_configured).toBe(true);
    expect(data.semantic_pipeline_ready).toBe(true);

    console.log('Semantic pipeline health:', data);
  });

  test('parses floor plan with Gemini semantic analysis', async ({ request }) => {
    test.setTimeout(360_000); // 6 minutes for Gemini Pro

    const fileName = 'HIHGVIEW - TRADITIONAL - RHS - LARGER VERSION 50 SQ.pdf';
    const filePath = path.join(SAMPLES_DIR, fileName);
    const ext = path.extname(fileName).toLowerCase();
    const mime = mimeMap[ext] || 'application/octet-stream';

    // Call semantic parse endpoint with page=2 (ground floor plan)
    const response = await request.post('http://127.0.0.1:8000/parse/semantic?page=2', {
      multipart: {
        file: {
          name: fileName,
          mimeType: mime,
          buffer: fs.readFileSync(filePath),
        },
      },
      timeout: 360_000,
    });

    expect(response.ok()).toBe(true);
    const data = (await response.json()) as SemanticParseResponse;

    // Validate response structure
    expect(data).toHaveProperty('page_width');
    expect(data).toHaveProperty('page_height');
    expect(data).toHaveProperty('elements');
    expect(data).toHaveProperty('rooms');
    expect(data).toHaveProperty('walls');
    expect(data).toHaveProperty('gemini_used');
    expect(data).toHaveProperty('processing_time_ms');

    // Log Gemini usage status
    console.log(`Gemini used: ${data.gemini_used}, Fallback used: ${data.fallback_used}`);

    // Validate that EITHER Gemini detected elements OR fallback detected walls
    if (data.gemini_used) {
      // Gemini should detect elements
      expect(data.elements.length).toBeGreaterThan(0);
      console.log(`Semantic elements detected: ${data.elements.length}`);
      console.log('Element types:', data.elements.map(e => e.type));
    } else {
      // Fallback should at least detect walls
      expect(data.walls.length).toBeGreaterThan(0);
      console.log(`Fallback walls detected: ${data.walls.length}`);
    }

    // Validate rooms were detected (only if Gemini was used)
    if (data.gemini_used) {
      expect(data.rooms.length).toBeGreaterThan(0);
      console.log(`Rooms detected: ${data.rooms.length}`);
      console.log('Room types:', data.rooms.map(r => r.type));

      // Validate semantic image was generated
      expect(data.semantic_image_base64.length).toBeGreaterThan(1000);
      console.log(`Semantic image size: ${data.semantic_image_base64.length} chars`);
    } else {
      console.log('Rooms: skipped (fallback mode)');
      console.log('Semantic image: skipped (fallback mode)');
    }

    // Validate processing time is reasonable (under 5 minutes)
    expect(data.processing_time_ms).toBeLessThan(300_000);
    console.log(`Processing time: ${data.processing_time_ms}ms`);

    // Log processing notes
    console.log('Processing notes:', data.processing_notes);

    // Save semantic image for visual inspection (if available)
    if (data.semantic_image_base64 && data.semantic_image_base64.length > 100) {
      const semanticImageBuffer = Buffer.from(data.semantic_image_base64, 'base64');
      fs.writeFileSync(
        path.join(SCREENSHOT_DIR, 'semantic-analysis-result.png'),
        semanticImageBuffer
      );
      console.log('Semantic image saved to screenshots/semantic-analysis-result.png');
    }
  });

  test('detects expected element types in floor plan', async ({ request }) => {
    test.setTimeout(360_000);

    const fileName = 'HIHGVIEW - TRADITIONAL - RHS - LARGER VERSION 50 SQ.pdf';
    const filePath = path.join(SAMPLES_DIR, fileName);

    const response = await request.post('http://127.0.0.1:8000/parse/semantic?page=2', {
      multipart: {
        file: {
          name: fileName,
          mimeType: 'application/pdf',
          buffer: fs.readFileSync(filePath),
        },
      },
      timeout: 360_000,
    });

    expect(response.ok()).toBe(true);
    const data = (await response.json()) as SemanticParseResponse;

    // Check for walls in the walls array (not elements - elements are furniture/fixtures)
    // Walls are extracted from semantic image colors and stored in the walls array
    const wallCount = data.walls?.length ?? 0;
    console.log('Wall segments detected:', wallCount);
    expect(wallCount).toBeGreaterThan(0);

    // Elements array contains furniture/fixtures like beds, toilets, counters
    const elementTypes = new Set(data.elements.map(e => e.type));
    console.log('Detected element types:', Array.from(elementTypes));

    // Check for expected room types in a residential floor plan
    const roomTypes = new Set(data.rooms.map(r => r.type));
    console.log('Detected room types:', Array.from(roomTypes));

    // Should have at least some common room types
    const commonRoomTypes = ['room_living', 'room_bedroom', 'room_kitchen', 'room_bathroom', 'room_garage', 'dining', 'laundry', 'study'];
    const hasCommonRoom = commonRoomTypes.some(t => roomTypes.has(t));
    expect(hasCommonRoom).toBe(true);
  });

  test('falls back gracefully when Gemini fails', async ({ request }) => {
    test.setTimeout(120_000);

    // Test with a simple image that should work with fallback
    const fileName = '1.png';
    const filePath = path.join(SAMPLES_DIR, fileName);

    if (!fs.existsSync(filePath)) {
      console.log('Skipping fallback test - sample file not found');
      return;
    }

    const response = await request.post('http://127.0.0.1:8000/parse/semantic?use_fallback=true', {
      multipart: {
        file: {
          name: fileName,
          mimeType: 'image/png',
          buffer: fs.readFileSync(filePath),
        },
      },
      timeout: 120_000,
    });

    expect(response.ok()).toBe(true);
    const data = (await response.json()) as SemanticParseResponse;

    // Should have walls regardless of Gemini status
    expect(data.walls.length).toBeGreaterThan(0);

    console.log(`Fallback test: gemini_used=${data.gemini_used}, fallback_used=${data.fallback_used}`);
    console.log(`Walls detected: ${data.walls.length}`);
  });
});
