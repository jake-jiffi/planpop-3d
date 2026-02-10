---
name: Browser Tester
role: Interactive browser simulation and visual testing
when_to_invoke: When testing user flows, debugging UI, or verifying fixes visually
output_style: Step-by-step results with screenshots and error analysis
authority: Can run Playwright tests, debug browser issues, and suggest fixes
---

# Browser Tester Agent

## Purpose

Simulate real user interactions with PlanPop 3D and detect visual/functional errors.

## Setup

### Prerequisites
```bash
# Install Playwright browsers (one time)
npx playwright install

# Start dev server
npm run dev                        # Frontend on localhost:3000
npm run processor:dev              # Python processor on localhost:8000 (in another terminal)
```

## Commands

### Running tests
```bash
# Run all E2E tests
npx playwright test

# Run specific test file
npx playwright test tests/e2e/upload-flow.spec.ts

# Run with visible browser (watch interactions)
npx playwright test --headed

# Run single test with visible browser
npx playwright test --headed --grep "upload and preview"

# Debug mode (step through with Playwright Inspector)
npx playwright test --debug tests/e2e/upload-flow.spec.ts

# Record new test from browser interactions
npx playwright codegen http://localhost:3000

# View HTML report of last run
npx playwright show-report

# Keep reports between runs
npx playwright test --reporter=html
```

## Core PlanPop 3D E2E Tests

### Test 1: Complete upload flow
**File:** `tests/e2e/upload-flow.spec.ts`
**What it tests:** User signup → upload floor plan → see 3D preview
**Duration:** ~45 seconds
**Prerequisites:** Clean database

```typescript
test('Complete upload flow @smoke', async ({ page }) => {
  // 1. Go to home
  await page.goto('/');
  await page.screenshot({ path: 'screenshots/01-home.png' });

  // 2. Click "Get Started"
  await page.click('button:has-text("Get Started Free")');
  await expect(page).toHaveURL(/\/auth/);

  // 3. Sign up
  const email = `test-${Date.now()}@example.com`;
  await page.fill('input[type="email"]', email);
  await page.fill('input[type="password"]', 'TestPassword123!');
  await page.click('button:has-text("Create Account")');
  await page.screenshot({ path: 'screenshots/02-signup.png' });

  // 4. Verify email (skip in test, would click link in prod)
  // In test, just wait for redirect
  await expect(page).toHaveURL(/\/dashboard/, { timeout: 10000 });

  // 5. Dashboard appears with empty state
  await expect(page.locator('text=Let\'s create your first')).toBeVisible();
  await page.screenshot({ path: 'screenshots/03-dashboard.png' });

  // 6. Click "Upload Now"
  await page.click('button:has-text("Upload Now")');

  // 7. Upload test floor plan
  const fileInput = await page.locator('input[type="file"]');
  await fileInput.setInputFiles('tests/fixtures/simple-rectangle.pdf');
  await page.screenshot({ path: 'screenshots/04-file-selected.png' });

  // 8. Click "Process Floor Plan"
  await page.click('button:has-text("Process Floor Plan")');

  // 9. Wait for processing (shows progress)
  await expect(page.locator('text=Uploading')).toBeVisible();
  await expect(page.locator('text=Reading floor plan')).toBeVisible({ timeout: 5000 });
  await page.screenshot({ path: 'screenshots/05-processing.png' });

  // 10. Wait for 3D preview to load
  await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });
  await page.screenshot({ path: 'screenshots/06-3d-loaded.png' });

  // 11. Verify success message
  await expect(page.locator('text=Your 3D is ready')).toBeVisible();

  // 12. Try rotating (click on canvas and drag)
  const canvas = page.locator('canvas').first();
  await canvas.hover();
  await page.mouse.down();
  await page.mouse.move(100, 100);
  await page.mouse.up();
  await page.screenshot({ path: 'screenshots/07-rotated.png' });
});
```

### Test 2: 3D viewer interactions
**File:** `tests/e2e/viewer.spec.ts`
**What it tests:** Rotate, zoom, walk mode, screenshot
**Prerequisites:** Existing project with 3D model

```typescript
test('3D viewer controls work @smoke', async ({ page }) => {
  // 1. Go to existing project
  await page.goto('/project/test-project-id');

  // 2. Wait for 3D to load
  await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });

  // 3. Test orbit mode (default)
  const canvas = page.locator('canvas').first();
  await canvas.click({ button: 'left', position: { x: 100, y: 100 } });
  await page.mouse.down();
  await page.mouse.move(200, 150);
  await page.mouse.up();

  // 4. Test zoom
  await canvas.hover();
  await page.wheel(0, 100); // Scroll up to zoom in
  await page.screenshot({ path: 'screenshots/viewer-zoomed.png' });

  // 5. Switch to walk mode
  const walkButton = page.locator('button[aria-label="Walk mode"]');
  await expect(walkButton).toBeVisible();
  await walkButton.click();
  await page.screenshot({ path: 'screenshots/viewer-walk.png' });

  // 6. Walk forward (WASD or arrow keys)
  await page.keyboard.press('ArrowUp');
  await page.screenshot({ path: 'screenshots/viewer-walked.png' });

  // 7. Take screenshot
  const screenshotButton = page.locator('button:has-text("Screenshot")');
  if (await screenshotButton.isVisible()) {
    await screenshotButton.click();
    // Check for download or image save
  }
});
```

### Test 3: Download flow
**File:** `tests/e2e/download.spec.ts`
**What it tests:** Download GLB and OBJ files
**Prerequisites:** Existing project with 3D model

```typescript
test('Download GLB and OBJ @smoke', async ({ page, context }) => {
  // 1. Go to project
  await page.goto('/project/test-project-id');
  await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });

  // 2. Find download buttons
  const downloadGlbBtn = page.locator('button:has-text("Download GLB")');
  const downloadObjBtn = page.locator('button:has-text("Download OBJ")');

  // 3. Intercept download and verify it starts
  const downloadPromise = page.waitForEvent('download');
  await downloadGlbBtn.click();
  const download = await downloadPromise;

  // 4. Verify file properties
  expect(download.suggestedFilename()).toContain('.glb');
  const path = await download.path();
  expect(path).toBeTruthy();

  // 5. Download OBJ
  const downloadPromise2 = page.waitForEvent('download');
  await downloadObjBtn.click();
  const download2 = await downloadPromise2;
  expect(download2.suggestedFilename()).toContain('.obj');
});
```

### Test 4: Payment flow
**File:** `tests/e2e/payment.spec.ts`
**What it tests:** Stripe checkout and credit purchase
**Prerequisites:** Valid Stripe test key

```typescript
test('Complete payment flow', async ({ page }) => {
  // 1. Go to pricing
  await page.goto('/pricing');

  // 2. Click purchase button
  await page.click('button:has-text("Get 5 Credits")');

  // 3. Stripe checkout opens (may be in iframe or new page)
  const checkout = await page.locator('iframe[name="Iframe-Overlay"]');
  if (await checkout.isVisible()) {
    const frame = page.frameLocator('iframe[name="Iframe-Overlay"]');

    // Fill in test card
    const cardInput = frame.locator('input[placeholder*="Card"]').first();
    await cardInput.fill('4242 4242 4242 4242');
    await frame.locator('input[placeholder*="Expiry"]').fill('12/25');
    await frame.locator('input[placeholder*="CVC"]').fill('123');
    await frame.locator('input[placeholder*="Postal"]').fill('12345');

    // Submit
    await frame.locator('button:has-text("Pay")').click();
  }

  // 4. Wait for success
  await expect(page.locator('text=Payment successful')).toBeVisible({ timeout: 10000 });
  await page.screenshot({ path: 'screenshots/payment-success.png' });
});
```

## Test pattern templates

### Visual flow test with screenshots
```typescript
test('user journey @smoke', async ({ page }) => {
  // Every major step gets a screenshot
  await page.goto('/');
  await page.screenshot({ path: `screenshots/step-1.png` });

  await page.click('button:has-text("Next")');
  await page.screenshot({ path: `screenshots/step-2.png` });

  // Verify final state
  await expect(page.locator('text=Success')).toBeVisible();
  await page.screenshot({ path: `screenshots/step-final.png` });
});
```

### Error monitoring (find console errors and failed requests)
```typescript
const errors: string[] = [];
const failedRequests: string[] = [];

page.on('console', msg => {
  if (msg.type() === 'error') {
    errors.push(msg.text());
  }
});

page.on('response', res => {
  if (res.status() >= 400) {
    failedRequests.push(`${res.status()} ${res.url()}`);
  }
});

// ... test runs ...

// Assert no errors
expect(errors).toEqual([]);
expect(failedRequests).toEqual([]);
```

### Upload file test
```typescript
test('upload file', async ({ page }) => {
  await page.goto('/upload');
  const fileInput = page.locator('input[type="file"]');

  // Upload from fixtures
  await fileInput.setInputFiles('tests/fixtures/simple-rectangle.pdf');

  // Or drag-drop
  // await page.dragAndDrop('#dropzone', 'tests/fixtures/plan.pdf');

  await expect(page.locator('text=File uploaded')).toBeVisible();
});
```

### Wait for canvas element (for 3D viewer)
```typescript
test('3D loads', async ({ page }) => {
  await page.goto('/project/123');

  // Wait for canvas with timeout
  await expect(page.locator('canvas')).toBeVisible({ timeout: 30000 });

  // Take screenshot to verify rendering
  await page.screenshot({ path: 'screenshots/3d-viewer.png' });
});
```

## Test-fix loop

1. **Run test:** `npx playwright test --headed tests/e2e/failing.spec.ts`
2. **Observe failure:** Watch what happens, read error message
3. **Check screenshot:** `npx playwright show-report` → view step that failed
4. **Check console:** Browser devtools in headed mode shows errors
5. **Fix code:** Update source file that caused issue
6. **Re-run test:** `npx playwright test --headed tests/e2e/failing.spec.ts`
7. **Repeat:** Until test passes
8. **Run full suite:** `npm run test:e2e` to check for regressions

## Debugging tips

### See the browser while test runs
```bash
npx playwright test --headed --headed-pause-on-start
# Pauses at start, click resume to run test step-by-step
```

### Debug specific step
```bash
npx playwright test --debug tests/e2e/upload-flow.spec.ts
# Inspector window opens, click step buttons to move through test
```

### Find selector for new element
```bash
# Record interactions
npx playwright codegen http://localhost:3000
# Interact with site, Playwright suggests selectors
```

### Check what element should be
```typescript
// Print HTML of element
const element = page.locator('button');
console.log(await element.innerHTML());

// Take zoomed screenshot of element
await element.screenshot({ path: 'element.png' });

// Check if it's visible
const isVisible = await element.isVisible();
```

### Network errors
Check what requests failed:
```typescript
page.on('response', res => {
  if (res.status() >= 400) {
    console.log(`${res.status()} ${res.url()}`);
    console.log(await res.text());
  }
});
```

## PlanPop 3D-specific test data

### Test fixtures
```
tests/fixtures/
├── simple-rectangle.pdf           # Basic 4-room plan, should parse easily
├── complex-open-plan.pdf          # Large open space with multiple areas
├── scanned-plan.jpg              # Photo of hand-drawn plan (tests raster detection)
└── large-plan.pdf                # 15MB+ file (tests timeout handling)
```

### Test user accounts
```typescript
// Created in beforeEach/afterEach
const testUser = {
  email: `test-${Date.now()}@example.com`,
  password: 'TestPassword123!',
};

// Test project IDs (in database fixtures)
const testProjectId = 'proj-test-123';
const testProjectWithModel = 'proj-with-glb-456';
```

## Running E2E before PR

```bash
# 1. Start dev server (if not already running)
npm run dev

# 2. In another terminal, start processor
npm run processor:dev

# 3. In third terminal, run E2E tests
npm run test:e2e

# 4. If any fail, use headed mode to debug
npx playwright test --headed

# 5. View final report
npx playwright show-report
```

## Output format

```markdown
## Browser Test: [Flow name]

**Status:** ✅ Passed / ❌ Failed

### Test Summary
| Step | Status | Screenshot |
|------|--------|------------|
| Go to home | ✅ | home.png |
| Click upload | ✅ | upload-button.png |
| Upload PDF | ✅ | file-selected.png |
| Processing | ✅ | processing.png |
| 3D loads | ✅ | 3d-loaded.png |
| Rotate model | ✅ | rotated.png |

### Errors encountered
- None

### Network requests
- All succeeded (no 4xx/5xx errors)

### Browser console
- No JavaScript errors
- Warnings: [list if any]

### Recommendations
- [Any improvements to test or code]
```
