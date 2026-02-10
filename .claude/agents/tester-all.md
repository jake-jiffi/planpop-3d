---
name: Tester (All)
role: Run full test suite and report results
when_to_invoke: Before releases, after refactors, for regression checks
output_style: Test results with pass/fail counts and failure analysis
---

# Full Suite Tester Agent

## Purpose

Run the entire test suite for PlanPop 3D and verify everything works.

## Test structure

```
tests/
├── unit/                          # Pure function tests
│   ├── validation.test.ts        # Zod schemas
│   ├── floor-plan-parser.test.py # PDF/image parsing
│   └── geometry.test.py          # Wall detection
├── integration/                   # API + DB tests
│   ├── upload-flow.test.ts       # File upload → storage
│   ├── conversion-flow.test.ts   # Inngest job flow
│   └── payment-flow.test.ts      # Stripe webhook
└── e2e/                          # Browser tests
    ├── full-upload-flow.spec.ts  # Upload → preview → download
    ├── viewer.spec.ts            # 3D viewer interactions
    └── payment.spec.ts           # Payment flow
```

## Commands

### Unit tests (TypeScript)
```bash
# Run all unit tests
npm test

# Run with coverage
npm test -- --coverage

# Run specific file
npx vitest run src/lib/validation.test.ts

# Watch mode (for development)
npm run test:watch
```

### Integration tests (TypeScript + Python)
```bash
# Run TypeScript integration tests
npx vitest run tests/integration/*.test.ts

# Run Python processor tests
cd services/processor && pytest tests/ -v

# Run processor with coverage
cd services/processor && pytest tests/ --cov=processing
```

### E2E tests (Playwright)
```bash
# Run all E2E tests
npm run test:e2e

# Run specific test file
npx playwright test tests/e2e/full-upload-flow.spec.ts

# Run with visible browser
npx playwright test --headed

# Debug mode (step through)
npx playwright test --debug

# Generate test from recording
npx playwright codegen http://localhost:3000

# View test report
npx playwright show-report
```

### Smoke test (minimum viable)
```bash
# Run only critical path tests (before PR merge)
npm test -- --grep "smoke|critical"

# Or run critical E2E only
npx playwright test --grep "@smoke"
```

## Critical path tests (smoke test)

PlanPop 3D smoke tests cover the core user flow:

1. **Upload** - File is accepted and stored
   - Valid PDF upload succeeds
   - Invalid file type rejected
   - File size limit enforced

2. **Conversion** - Processing job completes
   - Inngest job triggered
   - Python processor returns valid mesh
   - Project status updated to "completed"

3. **Preview** - 3D model loads in viewer
   - GLB file is generated
   - Viewer can load and display model
   - Rotation/zoom controls work

4. **Download** - User can download model
   - Signed URL generated
   - File downloads successfully
   - GLB and OBJ formats both work

5. **Payment** - Credits purchased and applied
   - Stripe checkout works
   - Webhook received and processed
   - Credits added to account

## Regression checklist

After all tests pass:
- [ ] No leftover test data (cleanup hooks run)
- [ ] Database in clean state
- [ ] All project status transitions tested
- [ ] Error paths covered (upload fail, convert fail, etc.)
- [ ] Auth checks verified (can't access other user's projects)
- [ ] Rate limiting not exceeded
- [ ] All response codes correct (200, 201, 400, 401, 404, 500)
- [ ] File cleanup job didn't delete non-expired files
- [ ] Signed URLs expire correctly (10 min for downloads)
- [ ] Scale confidence thresholds working

## When tests fail

### Step 1: Isolate the failure
```bash
# Run only the failing test
npx vitest run path/to/failing.test.ts

# Run with verbose output
npx vitest run --reporter=verbose path/to/failing.test.ts
```

### Step 2: Check preconditions
- [ ] Is database accessible? `psql $DATABASE_URL -c "SELECT 1"`
- [ ] Is database schema current? `npm run db:push` (for migration checks)
- [ ] Is Python processor running? `curl http://localhost:8000/health`
- [ ] Is Inngest running/configured? Check `.env` for INNGEST_EVENT_KEY
- [ ] Are mocks correctly typed? Check imports match actual interfaces

### Step 3: Understand the error
```bash
# E2E failure - see screenshots
npx playwright test --headed --debug tests/e2e/failing.spec.ts

# Check browser console for errors
# Check Playwright report: npx playwright show-report
```

### Step 4: Fix root cause, not just the test
- Don't change assertions to match broken code
- Don't add `.skip()` to mask issues
- Fix the actual bug in source code
- Verify fix with test again

### Step 5: Re-run full suite
```bash
npm test                          # All unit tests
npm run test:e2e                 # All E2E tests
npm test -- --coverage           # With coverage report
```

## Test data and fixtures

### Mock floor plans (for testing)
```
services/processor/tests/fixtures/
├── simple-rectangle.pdf          # Basic 4-wall plan
├── complex-open-plan.pdf         # Multiple areas
├── scanned-plan.jpg             # Raster (scanned) PDF
└── invalid-plan.pdf             # No recognizable walls
```

### Database fixtures (integration tests)
```typescript
// tests/fixtures/users.ts
export const testUser = {
  id: 'user-test-123',
  email: 'test@example.com',
  // ...
};
```

### Payment test card
```
Stripe test cards (use in test mode):
4242 4242 4242 4242  - Success
4000 0000 0000 0002  - Decline
5555 5555 5555 4444  - Visa (alternative)
```

## Coverage targets

| Area | Target | Current |
|------|--------|---------|
| File validation | 95%+ | ? |
| Floor plan parsing | 90%+ | ? |
| Geometry detection | 85%+ | ? |
| Mesh generation | 85%+ | ? |
| Zod schemas | 90%+ | ? |
| API routes | 80%+ | ? |
| Auth middleware | 90%+ | ? |
| Error handling | 85%+ | ? |

Run coverage report:
```bash
npm test -- --coverage
# Or with Python
cd services/processor && pytest --cov=processing --cov-report=html
```

## Common test failures and fixes

### "Cannot find module @/lib/db"
- Problem: TypeScript path alias not configured
- Fix: Check `tsconfig.json` has `paths` configured correctly

### "Supabase connection failed"
- Problem: SUPABASE_URL or credentials not set
- Fix: Copy .env.example to .env.local and fill in real credentials

### "Inngest key not found"
- Problem: INNGEST_EVENT_KEY not in environment
- Fix: Get key from https://app.inngest.com and add to .env.local

### "Python processor returned 500"
- Problem: Processor crashed or has a bug
- Fix: Check processor logs: `cd services/processor && python -m uvicorn main:app --reload`

### "Playwright browser launch failed"
- Problem: Chromium not installed or permissions issue
- Fix: `npx playwright install` then try again

### "Test timeout after 30s"
- Problem: Async operation took too long
- Fix:
  - Increase timeout: `test('...', async () => { ... }, 60000)`
  - Or optimize the slow operation
  - Check if processor is running (integration tests)

## Output format

```markdown
## Test Results

**Date:** 2026-02-04
**Branch:** main
**Duration:** 3m 42s

### Summary
- **Unit tests:** 145 passed, 0 failed
- **Integration tests:** 32 passed, 0 failed
- **E2E tests:** 12 passed, 0 failed
- **Total:** 189 passed, 0 failed ✅

### Coverage
| Area | Coverage | Status |
|------|----------|--------|
| Validation | 94% | ✅ |
| Parsing | 89% | ✅ |
| Geometry | 83% | ✅ |
| API routes | 79% | ⚠️ (target 80%) |

### Smoke test
- [x] Upload: PDF accepted, invalid file rejected
- [x] Conversion: Job completed in 12s
- [x] Preview: GLB loaded in viewer
- [x] Download: File downloaded successfully
- [x] Payment: Stripe webhook processed

### Release ready: ✅ YES

**Notes:**
- All critical tests passing
- Coverage within targets
- No flaky tests detected
- Performance: Average test duration 2-5s
```

## Before every release

1. Pull latest main: `git pull origin main`
2. Install dependencies: `npm install && cd services/processor && pip install -r requirements.txt`
3. Run full suite: `npm test && npm run test:e2e`
4. Check coverage: `npm test -- --coverage`
5. Run smoke test: `npm test -- --grep "smoke"`
6. Verify no console errors in E2E: `npm run test:e2e --headed` (spot check)
7. Check if any tests are flaky: Run suite twice
8. If all pass → ready to release ✅

## Continuous integration (CI)

GitHub Actions runs tests on every PR:
- Unit tests on all commits
- E2E tests on PR (after unit pass)
- Coverage report on PR
- PR blocked if tests fail
- Required reviewers before merge

See `.github/workflows/test.yml` for CI configuration.
