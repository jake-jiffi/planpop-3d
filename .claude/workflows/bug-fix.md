# Bug Fix Workflow

## Triage phase: Understand the problem

### 1. Reproduce the bug
- [ ] Get exact reproduction steps from issue
- [ ] Try to reproduce locally
- [ ] Test with multiple floor plans (vector, raster, edge cases)
- [ ] Test on multiple browsers/devices if UI bug
- [ ] Document: Does it happen every time or intermittently?

### 2. Gather diagnostic information
- [ ] Browser: Chrome/Firefox/Safari/Edge? What version?
- [ ] Floor plan type: Vector PDF (CAD)? Raster (scanned)? Photo?
- [ ] Plan size: Small (< 1MB)? Medium (1-5MB)? Large (5-20MB)?
- [ ] Scale setting: Auto-detected? Manual override? What confidence level?
- [ ] Conversion ID (from console or project page)
- [ ] Error message (if any) - check browser console for JavaScript errors
- [ ] Network tab - any failed requests?

### 3. Determine severity
- [ ] **Critical:** Feature completely broken, blocks all users
- [ ] **High:** Feature partially broken or affects many users
- [ ] **Medium:** Feature has issues but users can work around
- [ ] **Low:** Minor issue, cosmetic, rare edge case

### 4. Identify root cause area
- [ ] **Upload:** File not uploading or validation rejecting valid files?
- [ ] **Conversion:** Processing failing, slow, or producing bad output?
- [ ] **Processor:** Python microservice error, wall detection failing?
- [ ] **Viewer:** 3D model not loading, controls not working, performance issue?
- [ ] **Export:** Download button not working, wrong format, corrupted file?
- [ ] **Payment:** Credit system not working, payment webhook failing?
- [ ] **Auth:** User can't access their own projects, session issue?

---

## Investigation phase: Find the root cause

### If it's a conversion/processor issue:

1. [ ] Check Sentry for processor errors
2. [ ] Run processor locally with same floor plan
3. [ ] Check PyMuPDF output (PDF parsing)
4. [ ] Check OpenCV output (raster detection)
5. [ ] Check wall detection output (geometry)
6. [ ] Check mesh generation output (3D math)
7. [ ] Add debug logging to narrow down which step fails

### If it's a viewer issue:

1. [ ] Check browser console for JavaScript errors
2. [ ] Check DevTools - is model loaded? Check Network tab
3. [ ] Check Three.js scene - is model in scene? Right position?
4. [ ] Check rendering - is it a performance issue? Check FPS in DevTools
5. [ ] Check controls - are they receiving input? Add console logs

### If it's an upload issue:

1. [ ] Check file validation - is MIME type correct?
2. [ ] Check magic bytes - is file actually valid PDF/image?
3. [ ] Check Supabase storage - did file upload?
4. [ ] Check server logs - any errors in Node.js?
5. [ ] Check database - is project record created?

### If it's a payment issue:

1. [ ] Check Stripe dashboard - is charge recorded?
2. [ ] Check webhook logs - was webhook delivered?
3. [ ] Check webhook signature - is it verified?
4. [ ] Check database - are credits added?
5. [ ] Check idempotency - did same event process twice?

---

## Fix phase: Implement the solution

### 1. Write a failing test
- [ ] Create a test that reproduces the bug
- [ ] Test should fail with current code
- [ ] Test should pass once bug is fixed
- [ ] Use actual floor plan fixture if conversion issue

### 2. Identify fix location
- [ ] Is it a one-line fix or bigger refactor?
- [ ] What's the minimal change needed?
- [ ] Will fix break anything else?

### 3. Implement the fix
- [ ] Make minimal change to fix bug
- [ ] Add error handling if missing
- [ ] Add helpful error message if user-facing
- [ ] Test the fix with original reproduction case

### 4. Fix-specific considerations

#### For conversion issues:
- [ ] Test with vector PDF (CAD export)
- [ ] Test with raster PDF (scanned)
- [ ] Test with poor quality scan
- [ ] Verify performance still < 30 seconds
- [ ] Check scale confidence calculation

#### For viewer issues:
- [ ] Test in orbit mode
- [ ] Test in walk-through mode
- [ ] Check FPS with large models
- [ ] Test on mobile browser
- [ ] Verify controls responsive

#### For scale detection issues:
- [ ] Test with plans at different scales
- [ ] Verify automatic scale detection works
- [ ] Test manual scale override
- [ ] Check confidence scoring

#### For payment issues:
- [ ] Test in Stripe test mode
- [ ] Verify webhook signature validation
- [ ] Test idempotency (process same event twice)
- [ ] Check credits actually added to user account

### 5. Add regression test
- [ ] Make sure test covers the specific bug
- [ ] Make sure test would have caught this earlier
- [ ] Commit test with bug fix

---

## Review phase: Quality checks

### Testing
- [ ] Test that reproduces bug now passes
- [ ] All other tests still passing
- [ ] Integration tests pass (full flow)
- [ ] E2E smoke tests pass

### Code quality
- [ ] Code follows project style guide
- [ ] No console.error or warnings introduced
- [ ] Error messages helpful (not stack traces)
- [ ] Comments explain WHY, not WHAT

### PlanPop 3D specific
- [ ] Tested with actual floor plans (vector, raster, edge cases)
- [ ] Performance not degraded
- [ ] Doesn't break related features
- [ ] Error message helpful to Dave (our primary user)

### Security
- [ ] No new security vulnerabilities introduced
- [ ] Auth/permission checks still correct
- [ ] No secrets exposed in logs or errors

### Performance
- [ ] Conversion time still < 30 seconds
- [ ] Viewer FPS still meets target
- [ ] No memory leaks introduced

---

## Deployment phase

### Pre-deployment
- [ ] PR approved by team
- [ ] All tests passing in CI
- [ ] Reproduction case confirmed fixed
- [ ] No regressions in related features

### Deployment
- [ ] If database change: run migrations
- [ ] If processor change: restart Python service
- [ ] Deploy code
- [ ] Test fix on production

### Post-deployment
- [ ] Verify bug is fixed in production
- [ ] Monitor error logs for regressions
- [ ] Monitor conversion success rate
- [ ] Monitor viewer performance

---

## Troubleshooting common PlanPop 3D issues

### "Conversion fails silently" / "No 3D model generated"

**Common causes:**
1. PyMuPDF fails to parse PDF
2. Wall detection finds no lines
3. Mesh generation fails

**Investigation:**
- [ ] Check Sentry for exception
- [ ] Test with same floor plan locally
- [ ] Add debug logging to processor
- [ ] Check if file is actually PDF (magic bytes)
- [ ] Try with different floor plan (vector vs raster)

**Common fixes:**
- Handle corrupted PDF gracefully
- Add fallback if wall detection fails
- Show user helpful error message
- Suggest user try manual scale if auto-detection fails

### "Scale is wrong in 3D model"

**Common causes:**
1. Scale auto-detection failed
2. User set wrong scale manually
3. Reference measurement misunderstood

**Investigation:**
- [ ] What's the confidence score for scale?
- [ ] Did user manually override scale?
- [ ] Compare visual dimensions in plan vs output

**Common fixes:**
- Improve scale detection algorithm
- Show confidence score to user
- Make manual scale override more prominent
- Add guidance for setting scale manually

### "Viewer is slow / low FPS"

**Common causes:**
1. Model has too many polygons
2. Browser/device underpowered
3. Too many lights/effects in scene
4. Memory leak in viewer

**Investigation:**
- [ ] Check FPS in DevTools
- [ ] Check DevTools memory usage
- [ ] Count polygons in model (should be < 100k)
- [ ] Test on different device

**Common fixes:**
- Simplify mesh generation (reduce polygon count)
- Add LOD (level of detail) for large models
- Optimize Three.js rendering
- Show performance warning for large models

### "Payment webhook not processing"

**Common causes:**
1. Webhook signature verification fails
2. Event processing fails
3. Credits not actually added

**Investigation:**
- [ ] Check Stripe webhook logs
- [ ] Verify webhook secret in env vars
- [ ] Check database for credit record
- [ ] Check server logs for errors

**Common fixes:**
- Verify webhook secret is correct
- Add error logging to webhook handler
- Add idempotency check (prevent duplicate processing)
- Add dead-letter queue for failed webhooks

### "File upload fails with validation error"

**Common causes:**
1. MIME type mismatch
2. File is corrupted
3. File size limit exceeded

**Investigation:**
- [ ] What's the actual error message?
- [ ] What MIME type does browser report?
- [ ] What are magic bytes of file?
- [ ] What's the actual file size?

**Common fixes:**
- Accept more MIME types (some PDFs report as application/octet-stream)
- Check magic bytes, not just MIME type
- Show helpful error message explaining limit
- Suggest compressing PDF if too large

---

## Definition of Done (Bug Fix)

A bug fix is complete when:

- [ ] Bug reproduced and root cause identified
- [ ] Minimal fix implemented
- [ ] Failing test written and now passing
- [ ] All other tests still passing
- [ ] Tested with real floor plans (vector, raster, edge cases)
- [ ] No performance regression
- [ ] Error message helpful to users
- [ ] Code reviewed and approved
- [ ] Deployed to production
- [ ] Monitored for 24+ hours - no regressions
