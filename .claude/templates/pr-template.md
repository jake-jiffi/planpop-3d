# Pull Request: [Brief Title]

## Description
[1-2 sentence summary of the changes]

## Type of Change
- [ ] New feature (floor plan parsing, viewer improvement, export format)
- [ ] Bug fix (conversion failure, viewer glitch, payment issue)
- [ ] Enhancement to existing feature
- [ ] Refactoring (no user-facing changes)
- [ ] Documentation
- [ ] Dependencies (package upgrades, service updates)

## Changes Made
- [Change 1]
- [Change 2]
- [Change 3]

## PlanPop 3D Specific Checklist

### Frontend Changes (if applicable)
- [ ] Tested in 3D viewer with sample floor plans (orbit and walk modes)
- [ ] Tested with multiple file formats: PDF vector, PDF raster (scanned), PNG, JPEG
- [ ] Mobile responsive (tested on phone/tablet if UI changes)
- [ ] Accessible (keyboard navigation, screen reader tested if input/button changes)
- [ ] Loading states clear and user-facing errors helpful
- [ ] Download buttons work (GLB and OBJ formats)

### Python Processor Changes (if applicable)
- [ ] Tested with vector PDF floor plans (from CAD export)
- [ ] Tested with raster PDF floor plans (scanned/photographed)
- [ ] Tested with edge cases: very small/large files, complex layouts, poor scans
- [ ] No new dependencies without reviewing cost/security
- [ ] Error handling clear (user sees helpful message, not stack trace)
- [ ] Performance checked (conversion stays under 30 seconds)

### API/Database Changes (if applicable)
- [ ] Request/response validated with Zod
- [ ] Auth check present (session verified, user owns resource)
- [ ] RLS policies updated if new tables
- [ ] Tested with postman/curl against actual endpoint
- [ ] Rate limiting considered for new endpoints

### Conversion Pipeline Changes (if applicable)
- [ ] Inngest function tested end-to-end (file upload → 3D output)
- [ ] Error handling includes retry logic where appropriate
- [ ] Storage paths follow user isolation pattern: `uploads/{userId}/{projectId}/*`
- [ ] Signed URLs generated with appropriate expiry (10 min for downloads)
- [ ] Conversion ID tracked for debugging

### Payment/Subscription Changes (if applicable)
- [ ] Stripe webhook signature verified
- [ ] Idempotency key prevents duplicate processing
- [ ] Credit logic verified (user can download after payment)
- [ ] Test mode vs live mode clearly separated
- [ ] Webhook test with Stripe CLI included

### Security Checklist
- [ ] No secrets in code (API keys in environment vars only)
- [ ] File uploads validated server-side (MIME type + magic bytes)
- [ ] SQL queries use Drizzle (no string concatenation)
- [ ] User input sanitized if displayed
- [ ] No auth bypass possible with this change

### Testing
- [ ] Unit tests added for new functions/utilities
- [ ] Integration tests added for API routes
- [ ] E2E smoke test for critical flows (upload → view → download)
- [ ] Manual testing with sample floor plans (good scans, poor scans, different scales)

## Testing Instructions

### How to test this PR:
1. [Step 1]
2. [Step 2]
3. [Step 3]

### Test files to use:
- **Vector PDF:** [Link to sample vector floor plan if available]
- **Raster PDF:** [Link to sample scanned floor plan if available]
- **Edge case:** [Description of edge case floor plan]

## Related Issues
Closes #[issue number]
Related to #[issue number]

## Screenshots/Demos (if UI changes)
[Add screenshots of before/after if visual changes]

[Add GIF or video link if interaction testing needed]

## Performance Impact
- **Conversion time:** [X seconds per 1MB file] (or "no change")
- **Viewer responsiveness:** [FPS target in orbit/walk modes]
- **Bundle size:** [+/- X KB] (or "no change")

## Deployment Notes
- [ ] Requires database migration (if yes, migration in `drizzle/migrations/`)
- [ ] Requires environment variable setup (list below)
- [ ] Requires Python processor restart
- [ ] Safe to deploy anytime (or "must coordinate with X")

**Environment variables needed:**
```
[LIST IF APPLICABLE]
```

## Rollback Plan
If something goes wrong, we can:
1. [Rollback step 1]
2. [Rollback step 2]

## Reviewer Notes
[Any additional context for reviewers, tricky areas, decisions made]

---

## Before you merge:
- [ ] All tests passing (npm test, pytest for Python changes)
- [ ] No console.error or warnings introduced
- [ ] Code follows project style guide (naming, imports, error handling)
- [ ] Commit messages follow conventions (see commit-conventions.md)
- [ ] No TODO/FIXME left without timeline
- [ ] At least one approval from team
