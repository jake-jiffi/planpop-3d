# Refactoring Workflow

## Planning phase: Justify the refactor

Before starting, make sure the refactor is worth doing.

### 1. Define the problem
- [ ] What's the pain point? (Hard to maintain, duplicated code, poor performance, unclear logic?)
- [ ] How does it affect the team? (Velocity, bugs, onboarding?)
- [ ] What's the cost of NOT refactoring? (Accumulating technical debt, future bugs?)

### 2. Define success criteria
- [ ] What will be better after refactoring? (Faster? Clearer? Easier to test?)
- [ ] How will we measure it? (Code metrics, performance, developer time?)
- [ ] What's the acceptable risk? (We can't break anything)

### 3. Scope the refactor
- [ ] Is it isolated or does it affect many systems?
- [ ] Will it require breaking changes? (API changes, data model changes?)
- [ ] How long will it take? (A few hours? A few days?)
- [ ] Can it be done incrementally or all at once?

### 4. Plan backward compatibility
- [ ] Can old code coexist with new code temporarily?
- [ ] Do we need a migration period?
- [ ] Can we refactor without users noticing?

---

## Refactoring phase: Make changes incrementally

### RULE: Maintain working code at all times

Never refactor and add features in the same PR. Pure refactor = no behavior change.

### 1. Extract and test first
- [ ] Identify the code to refactor
- [ ] Write tests that cover its current behavior
- [ ] Run tests to verify they pass
- [ ] Commit the tests (even though code hasn't changed yet)

### 2. Refactor in small, logical steps
- [ ] Refactor one function/component at a time
- [ ] Run tests after each step
- [ ] Commit working code frequently
- [ ] If tests break, you've refactored too much - split into smaller steps

### 3. Be cautious with...

#### Python processor refactoring
- [ ] Test with multiple floor plan types (vector, raster, edge cases)
- [ ] Verify conversion time still < 30 seconds
- [ ] Don't change algorithm logic - only code structure
- [ ] Performance test before/after

#### 3D Viewer refactoring
- [ ] Test in both orbit and walk-through modes
- [ ] Check FPS before/after (must maintain or improve)
- [ ] Test with large models
- [ ] Test on low-end devices/browsers
- [ ] Make sure controls still responsive

#### Database refactoring
- [ ] Write migration for schema changes
- [ ] Test migration with prod-like data
- [ ] Ensure RLS policies still work
- [ ] Test queries still correct and performant

#### API refactoring
- [ ] Keep endpoints backward compatible if possible
- [ ] If breaking change, deprecate old endpoint first
- [ ] Test all API routes
- [ ] Check error handling still works

---

## Common refactoring patterns

### Extracting a utility function

```typescript
// Before: Duplicated logic in multiple components
function ComponentA() {
  const result = value * 1000 / 25.4; // Convert mm to inches
  return <div>{result}</div>;
}

function ComponentB() {
  const result = value * 1000 / 25.4; // Same logic repeated
  return <span>{result}</span>;
}

// Step 1: Write test
// lib/utils/convert.test.ts
describe('convertMmToInches', () => {
  it('converts millimeters to inches', () => {
    expect(convertMmToInches(25.4)).toBe(1);
    expect(convertMmToInches(254)).toBe(10);
  });
});

// Step 2: Extract function
// lib/utils/convert.ts
export function convertMmToInches(mm: number): number {
  return (mm * 1000) / 25.4;
}

// Step 3: Update components
function ComponentA() {
  const result = convertMmToInches(value);
  return <div>{result}</div>;
}

function ComponentB() {
  const result = convertMmToInches(value);
  return <span>{result}</span>;
}

// Step 4: Commit with message:
// refactor(utils): extract mm-to-inches conversion
```

### Renaming for clarity

```typescript
// Before: Unclear name
function processFloorPlan(data: Buffer): Mesh { ... }

// Step 1: Add new function with better name
function convertFloorPlanToPdf(data: Buffer): Mesh {
  return processFloorPlan(data);
}

// Step 2: Update callers to use new name
const mesh = convertFloorPlanToPdf(buffer);

// Step 3: Test still passing
npm test

// Step 4: Once all callers updated, remove old function
// (Don't keep both - too confusing)

// Step 5: Commit
// refactor(processor): rename processFloorPlan to convertFloorPlanToPdf
```

### Breaking large function into smaller ones

```typescript
// Before: 200-line function doing many things
async function convertFloorPlan(projectId: string) {
  // 50 lines: download file
  // 50 lines: parse PDF
  // 50 lines: detect walls
  // 50 lines: generate mesh
}

// Step 1: Write tests for whole function
npm test  // All passing

// Step 2: Extract first sub-function
async function downloadFloorPlan(projectId: string): Promise<Buffer> {
  // 50 lines moved here
}

async function convertFloorPlan(projectId: string) {
  const file = await downloadFloorPlan(projectId);
  // Rest of logic
}

npm test  // Still passing

// Step 3: Extract next sub-function
async function parseFloorPlanPdf(data: Buffer): Promise<ParsedPlan> {
  // 50 lines moved here
}

async function convertFloorPlan(projectId: string) {
  const file = await downloadFloorPlan(projectId);
  const parsed = await parseFloorPlanPdf(file);
  // Rest of logic
}

npm test  // Still passing

// Continue for each sub-function...

// Final result:
async function convertFloorPlan(projectId: string) {
  const file = await downloadFloorPlan(projectId);
  const parsed = await parseFloorPlanPdf(file);
  const walls = await detectWalls(parsed);
  const mesh = await generateMesh(walls);
  return mesh;
}

// Much clearer!
```

### Consolidating similar components

```typescript
// Before: UploadBox and DownloadBox components that are very similar
function UploadBox() { ... }
function DownloadBox() { ... }

// Step 1: Write tests for both
npm test  // Both passing

// Step 2: Create generic Box component
function FileBox({ mode }: { mode: 'upload' | 'download' }) {
  if (mode === 'upload') { ... }
  if (mode === 'download') { ... }
}

// Step 3: Update callers
function UploadBox() {
  return <FileBox mode="upload" />;
}

function DownloadBox() {
  return <FileBox mode="download" />;
}

npm test  // Still passing

// Step 4: Consider removing wrapper components if not needed
// Or keep them for backward compatibility if other code imports them
```

---

## Review phase: Quality checks

### Behavior validation
- [ ] All tests still passing
- [ ] No features changed (refactor only)
- [ ] No breaking API changes
- [ ] Error handling unchanged
- [ ] Performance same or better

### PlanPop 3D specific
- [ ] Conversion time not increased
- [ ] Viewer performance not degraded
- [ ] No degradation in upload/download
- [ ] Error messages still helpful

### Code quality
- [ ] Code clearer/easier to understand
- [ ] Duplicated code eliminated
- [ ] Functions smaller and focused
- [ ] Comments unnecessary (code is self-documenting)

### Performance
- [ ] Memory usage same or better
- [ ] Execution time same or better
- [ ] No new bottlenecks introduced

---

## Deployment phase

### Pre-deployment
- [ ] PR approved by team
- [ ] All tests passing in CI
- [ ] No behavior changes (pure refactor)
- [ ] Performance metrics stable

### Deployment
- [ ] Deploy code
- [ ] Run smoke tests

### Post-deployment
- [ ] Monitor error rate (should be unchanged)
- [ ] Monitor performance metrics (should be unchanged)
- [ ] Watch for any unexpected issues

---

## Refactoring checklist by area

### Python processor refactoring
- [ ] Extract functions for readability
- [ ] Remove duplicated PDF parsing logic
- [ ] Test with vector PDFs
- [ ] Test with raster PDFs
- [ ] Measure conversion time before/after
- [ ] Check error handling still works

### 3D viewer refactoring
- [ ] Component extraction (break large components)
- [ ] Extract Three.js setup to separate function
- [ ] Extract control logic
- [ ] Test in orbit mode (FPS maintained)
- [ ] Test in walk-through mode (FPS maintained)
- [ ] Test on mobile browser
- [ ] Test with large models

### Database refactoring
- [ ] Consolidate queries
- [ ] Extract common filters
- [ ] Remove unused migrations
- [ ] Add indexes if missing
- [ ] Test query performance
- [ ] Update TypeScript types

### API refactoring
- [ ] Consolidate similar routes
- [ ] Extract common validation
- [ ] Simplify error handling
- [ ] Test all routes still work
- [ ] Check response shapes unchanged

---

## When to NOT refactor

- [ ] Code is stable and working fine
- [ ] Team is under time pressure
- [ ] Customer is waiting for a bug fix
- [ ] You don't fully understand the code yet
- [ ] There are no tests (add tests first!)
- [ ] You're trying to "improve architecture" without concrete pain point

Focus on reducing pain, not achieving perfection. A small refactor that helps team velocity is better than a perfect refactor that takes weeks.

---

## Definition of Done (Refactor)

A refactor is complete when:

- [ ] All tests passing
- [ ] No behavior changes (refactor only, no features added)
- [ ] Code clearer/easier to maintain
- [ ] No performance regression
- [ ] Performance metrics documented (if applicable)
- [ ] Code reviewed and approved
- [ ] Deployed to production
- [ ] Error rate unchanged
- [ ] Performance metrics unchanged
