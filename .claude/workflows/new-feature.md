# New Feature Workflow

## Pre-work: Planning phase

Before starting implementation, complete these discovery steps.

### 1. Clarify the requirement
- [ ] Which user persona(s) does this serve? (Dave/Sarah/Marcus/Jenny)
- [ ] What's the problem statement (why does PlanPop 3D need this)?
- [ ] What's the user story? ("As a [persona], I want...")
- [ ] What's the success metric? (How will we know it worked?)
- [ ] What are the constraints? (Performance, file size limits, browser support, etc.)

### 2. Check impact on conversion pipeline
- [ ] Does this affect PDF/image parsing? (PyMuPDF, OpenCV changes)
- [ ] Does this affect geometry detection? (Wall detection, corner finding)
- [ ] Does this affect mesh generation? (Extrusion, ceiling, geometry)
- [ ] Does this affect 3D viewer? (New controls, new visualization modes)
- [ ] Does this affect export? (New formats, new options)
- [ ] Does this affect payments/credits? (New feature behind paywall?)

### 3. Design the solution
- [ ] Create rough mockups if UI changes
- [ ] Design API endpoints (if new API needed)
- [ ] Design database schema changes (if any)
- [ ] Document Python processor changes needed
- [ ] Think through error cases

### 4. Identify testing needs
- [ ] What test fixtures needed? (Which floor plan types?)
- [ ] Edge cases to test? (Small/large files, poor scans, etc.)
- [ ] Performance targets? (Conversion still < 30 seconds?)

---

## Work phase: Implementation

### 1. Database schema (if needed)
- [ ] Create or update Drizzle schema in `drizzle/schema.ts`
- [ ] Write migration: `npm run db:generate`
- [ ] Test migration locally
- [ ] Add related types to `src/types/`

### 2. Python processor (if needed)
- [ ] Update processor code in `services/processor/processing/`
- [ ] Add unit tests for new functions
- [ ] Test with sample floor plans (vector PDF, raster PDF, edge cases)
- [ ] Verify performance (still < 30 seconds total)
- [ ] Update requirements.txt if new dependencies
- [ ] Document new endpoints or functions with docstrings

### 3. Backend API routes
- [ ] Create or update API route in `app/api/*/route.ts`
- [ ] Add Zod validation schema for inputs
- [ ] Add authentication/authorization checks
- [ ] Add error handling with user-friendly messages
- [ ] Add unit tests for route logic
- [ ] Test with Postman/curl

### 4. Database service layer
- [ ] Create functions in `lib/services/` for business logic
- [ ] Add Drizzle queries in `lib/db/queries/`
- [ ] Add integration tests
- [ ] Ensure RLS policies are correct if new tables

### 5. Frontend - server components (data fetching)
- [ ] Create server components in `app/(auth)/*/` if fetching needed
- [ ] Fetch all data server-side
- [ ] Handle auth and permission checks
- [ ] Pass data to client components

### 6. Frontend - client components (interactivity)
- [ ] Create client components in `components/`
- [ ] Add proper TypeScript types
- [ ] Handle loading, error, and success states
- [ ] Add proper error messages (user-friendly, not stack traces)
- [ ] Implement accessibility (keyboard nav, screen reader tested)
- [ ] Test on mobile and desktop

### 7. 3D Viewer changes (if applicable)
- [ ] Update Three.js/React Three Fiber code
- [ ] Test rendering performance in orbit AND walk-through modes
- [ ] Add controls if new interaction needed
- [ ] Test with various model sizes
- [ ] Verify FPS target maintained

### 8. Testing
- [ ] Write unit tests for utilities, services
- [ ] Write integration tests for API routes
- [ ] Write E2E tests for critical user flows
- [ ] Test with real floor plans (sample fixtures)
- [ ] Verify error handling (bad inputs, missing data, etc.)

### 9. Documentation
- [ ] Add JSDoc comments to public functions
- [ ] Update README if setup changes
- [ ] Document new API endpoints (in code or docs/)
- [ ] Add commit message explaining WHY not just WHAT

---

## Review phase: Quality checks

### Code quality
- [ ] All tests passing (npm test)
- [ ] No console.error or warnings
- [ ] Code follows style guide (naming, imports, error handling)
- [ ] No TODO/FIXME without timeline
- [ ] TypeScript strict mode - no `any`

### Performance
- [ ] Conversion time still < 30 seconds
- [ ] 3D viewer FPS still meets target
- [ ] Bundle size impact checked (npm run build)
- [ ] No memory leaks in viewer (check DevTools)

### PlanPop 3D specific
- [ ] Tested with vector PDFs (CAD exports)
- [ ] Tested with raster PDFs (scanned)
- [ ] Tested with poor quality scans (low contrast)
- [ ] Mobile responsive (if UI change)
- [ ] Accessible (keyboard, screen reader if input change)

### Security
- [ ] File uploads validated server-side
- [ ] Auth checks present for protected features
- [ ] No secrets in code (env vars only)
- [ ] Input validated with Zod
- [ ] RLS policies correct if DB changes

### Testing checklist
- [ ] Unit tests written and passing
- [ ] Integration tests for API routes
- [ ] E2E smoke test for critical flow
- [ ] Test data fixtures committed
- [ ] All edge cases covered

---

## Deployment phase

### Pre-deployment
- [ ] PR approved by team
- [ ] All tests passing in CI
- [ ] Staging environment tested (if available)
- [ ] Database migrations tested locally
- [ ] Environment variables documented
- [ ] Rollback plan documented

### Deployment
- [ ] Run database migrations
- [ ] Restart Python processor (if changes)
- [ ] Deploy frontend code
- [ ] Monitor for errors in Sentry/PostHog

### Post-deployment
- [ ] Test on production (smoke test)
- [ ] Monitor conversion success rate
- [ ] Monitor viewer performance
- [ ] Check error logs for issues
- [ ] Alert team to watch for problems

---

## Rollback plan

If the feature causes issues in production:

1. [ ] Identify the problem
2. [ ] Revert the code changes
3. [ ] If database schema changed, revert migration
4. [ ] Restart services
5. [ ] Verify old functionality works
6. [ ] Update team on status

**Timeline:** [Expected time to rollback, e.g., "15 minutes"]

---

## Definition of Done

A feature is complete when:

- [ ] All tests passing
- [ ] Code reviewed and approved
- [ ] Tested with multiple floor plan types (vector, raster, edge cases)
- [ ] Performance targets met (< 30 sec conversion, maintained viewer FPS)
- [ ] Error messages helpful to users
- [ ] Mobile-responsive (if UI change)
- [ ] Accessible (if input/button change)
- [ ] Security review complete
- [ ] Documentation/comments added
- [ ] Deployed to production
- [ ] Monitored and stable for 24+ hours

---

## Example: Adding walk-through mode to viewer

**Feature:** Allow users to "walk through" the 3D model with first-person camera controls

### Planning
- **Persona:** Dave (needs to show clients the space)
- **Problem:** Orbit view doesn't feel immersive, clients have trouble understanding space
- **Success metric:** Users can navigate through rooms with keyboard/mouse
- **Constraints:** Must work on desktop and tablet; performance critical (maintain 60 FPS)

### Implementation
1. **Viewer change:** Add first-person camera to Three.js scene
2. **Controls:** WASD keyboard + mouse look
3. **UI:** Toggle button to switch between orbit and walk modes
4. **Testing:** Test with large models, verify FPS on low-end devices

### Testing
- [ ] Generate 3D model
- [ ] Enter walk mode
- [ ] Walk through multiple rooms
- [ ] Check FPS stays above 60
- [ ] Test on mobile browser
- [ ] Test keyboard and mouse controls

### Review
- [ ] Performance target met (60 FPS)
- [ ] Works in both orbit and walk modes
- [ ] Mobile responsive
- [ ] Accessible (keyboard navigation works)
