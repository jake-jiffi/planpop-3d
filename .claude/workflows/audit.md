# System Audit Workflow

An audit is a comprehensive review of PlanPop 3D to identify risks, inefficiencies, and opportunities. Run audits quarterly or when major changes are made.

---

## Planning phase: Define scope

### 1. Determine audit focus
- [ ] **Full audit:** Security + performance + accuracy + operations
- [ ] **Security audit:** File uploads, auth, data access, secrets
- [ ] **Performance audit:** Conversion speed, viewer FPS, load times
- [ ] **Accuracy audit:** Conversion quality, scale detection, mesh validity
- [ ] **Operations audit:** Monitoring, logging, error handling

### 2. Assemble audit team
- [ ] Security engineer (if security focus)
- [ ] Performance engineer (if performance focus)
- [ ] Product manager (for accuracy/UX)
- [ ] DevOps/SRE (for operations)
- [ ] Tech lead (overall coordination)

### 3. Schedule audit
- [ ] Pick time when team available
- [ ] Block calendar (2-3 days for full audit)
- [ ] Coordinate access to systems
- [ ] Notify team of audit in progress

---

## Security audit: Protect user data

### 1. File upload security
- [ ] [ ] MIME type validation present (server-side)
- [ ] [ ] Magic bytes validation present
- [ ] [ ] File size limits enforced (< 20MB)
- [ ] [ ] Files renamed on upload (don't use user filename)
- [ ] [ ] Files stored in user-scoped paths (`uploads/{userId}/{projectId}/`)
- [ ] [ ] Signed URLs used for downloads (not public)
- [ ] [ ] Signed URL expiry reasonable (10 minutes for download)
- [ ] [ ] Files auto-deleted after retention period (30 days)
- [ ] [ ] File scanning for malicious content? (if available)

**Test:**
```bash
# Try to upload unsupported file type
curl -X POST http://localhost:3000/api/upload \
  -F "file=@document.txt" \
  -F "projectId=test"
# Should return 400 error

# Try to upload file > 20MB
# Should return 413 error

# Try to access other user's file with signed URL
curl https://storage.example.com/uploads/other-user/plan.pdf?token=old
# Should return 403 or expired error
```

### 2. Authentication & authorization
- [ ] [ ] All protected routes check session (server-side)
- [ ] [ ] Session verification uses Supabase.auth.getUser()
- [ ] [ ] Session token verified server-side, not trusted from client
- [ ] [ ] Session expiry reasonable (7 days)
- [ ] [ ] Logout clears session properly
- [ ] [ ] Password stored hashed (Supabase handles this)
- [ ] [ ] Rate limiting on auth endpoints (5 attempts per minute)
- [ ] [ ] No hardcoded test credentials

**Test:**
```bash
# Try to access protected route without auth
curl http://localhost:3000/api/projects
# Should return 401 Unauthorized

# Try to access other user's project
curl -H "Authorization: Bearer expired_token" \
  http://localhost:3000/api/projects/other-user-project
# Should return 401 or 404
```

### 3. Database security (RLS)
- [ ] [ ] All tables have RLS policies
- [ ] [ ] Users can only see their own projects
- [ ] [ ] Users can only see their own credits
- [ ] [ ] Users can only see their own orders
- [ ] [ ] No accidental public data exposure
- [ ] [ ] Admin routes (if any) protected

**Test:**
```sql
-- Test RLS: Create test user, try to query other user's data
SELECT * FROM projects WHERE user_id != auth.uid();
-- Should return 0 rows (RLS blocks access)
```

### 4. API security
- [ ] [ ] All user input validated with Zod
- [ ] [ ] SQL injection impossible (using Drizzle)
- [ ] [ ] No sensitive data in logs (API keys redacted)
- [ ] [ ] HTTPS enforced (not HTTP)
- [ ] [ ] CORS correctly configured (not `*`)
- [ ] [ ] Request size limits enforced
- [ ] [ ] No exposed error stack traces (generic error messages)

**Test:**
```bash
# Try SQL injection
curl -X POST http://localhost:3000/api/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "'; DROP TABLE projects; --"}'
# Should be safe (no SQL injection possible with Drizzle)

# Try XSS
curl -X POST http://localhost:3000/api/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "<script>alert(1)</script>"}'
# Should be sanitized before display
```

### 5. Stripe webhook security
- [ ] [ ] Webhook signature verified before processing
- [ ] [ ] Webhook secret in environment variables (not in code)
- [ ] [ ] Idempotency check prevents duplicate processing
- [ ] [ ] Event type verified before processing
- [ ] [ ] User ID verified from metadata

**Test:**
```bash
# Try to call webhook with wrong signature
curl -X POST http://localhost:3000/api/webhook/stripe \
  -H "stripe-signature: wrong_signature" \
  -H "Content-Type: application/json" \
  -d '{...}'
# Should return 400 Unauthorized
```

### 6. Secrets management
- [ ] [ ] No API keys in `.env` file (only `.env.local` which is gitignored)
- [ ] [ ] Production secrets in platform secrets (Vercel, etc.)
- [ ] [ ] Service role key only used server-side
- [ ] [ ] Anon key only for public operations
- [ ] [ ] No secrets in logs, errors, or monitoring
- [ ] [ ] Secrets rotated regularly (especially webhook secrets)

**Test:**
```bash
# Check git history for secrets
git log -p --all -S "STRIPE_SECRET" | head -20
# Should not find secrets in history

# Check environment vars
echo $STRIPE_SECRET_KEY
# Should return error or empty (not reveal value)
```

### 7. Security checklist summary
- [ ] Files secure from tampering
- [ ] User data isolated (RLS working)
- [ ] Auth tokens validated properly
- [ ] API inputs validated
- [ ] Webhooks verified
- [ ] Secrets protected
- [ ] Error messages don't leak info
- [ ] No obvious vulnerabilities found

---

## Performance audit: Speed matters

### 1. Conversion pipeline performance

#### Measurement setup
```bash
# Clear cache and measure baseline
time python processor/main.py
# Time each step:
# - PDF download: X seconds
# - PDF parsing: X seconds
# - Wall detection: X seconds
# - Mesh generation: X seconds
# - Export: X seconds
# - Total: X seconds (must be < 30)
```

#### Conversion time targets
- [ ] Small file (< 1MB): < 5 seconds
- [ ] Medium file (1-5MB): < 15 seconds
- [ ] Large file (5-20MB): < 25 seconds
- [ ] All within 30 second budget

**Test:**
```bash
# Process test files and measure times
for file in tests/fixtures/floor-plans/*; do
  time python processor/main.py "$file"
done
```

#### Identify bottlenecks
- [ ] Which step is slowest?
- [ ] Is it always the same step?
- [ ] Does it scale with file size?
- [ ] Are there obvious optimizations?

#### Python processor optimization opportunities
- [ ] PyMuPDF: Is caching enabled? Are we reading file multiple times?
- [ ] OpenCV: Are we using optimized version? Unnecessary copies?
- [ ] Geometry detection: Could we reduce polygon count?
- [ ] Mesh generation: Is triangulation optimal?
- [ ] Export: Are we compressing unnecessarily?

### 2. Viewer performance

#### FPS measurement
```javascript
// In browser console during viewer interaction
stats = new Stats();
document.body.appendChild(stats.dom);
// Watch FPS in corner - should stay 60+
```

#### Performance targets
- [ ] Orbit mode: 60 FPS (or 120 on high-end)
- [ ] Walk-through mode: 60 FPS
- [ ] Large models (100k+ polygons): acceptable FPS
- [ ] Mobile browser: acceptable FPS (30+ is okay)

**Test:**
```
1. Load 3D model
2. Open DevTools > Performance
3. Record while:
   - Rotating model (orbit mode)
   - Walking through space (walk-through mode)
   - Rapid mouse movements
4. Check FPS graph - should be flat at 60 or higher
```

#### Identify bottlenecks
- [ ] Is it GPU-bound (rendering) or CPU-bound (calculations)?
- [ ] Are there memory leaks (heap keeps growing)?
- [ ] Is model geometry too complex?
- [ ] Are there unnecessary renders?

#### Viewer optimization opportunities
- [ ] Model loading: Can we use LOD (level of detail)?
- [ ] Rendering: Are we rendering off-screen geometry?
- [ ] Textures: Are textures too large?
- [ ] Lights: Can we reduce number of lights?
- [ ] Controls: Is mouse event handling efficient?

### 3. Upload performance
- [ ] File selection instantly responsive
- [ ] Progress bar smooth
- [ ] Network bandwidth efficient
- [ ] Large files upload in < 2 minutes

**Test:**
```
1. Upload 20MB file
2. Watch network tab - should see steady upload
3. Check time taken
4. Measure bandwidth used
```

### 4. Page load performance

#### Lighthouse audit
```bash
# Run Lighthouse on production
lighthouse https://planpop3d.com/
# Target scores:
# - Performance: 90+
# - Accessibility: 90+
# - Best Practices: 90+
```

#### Core Web Vitals
- [ ] Largest Contentful Paint (LCP): < 2.5 seconds
- [ ] First Input Delay (FID): < 100 milliseconds
- [ ] Cumulative Layout Shift (CLS): < 0.1

**Measure:**
```bash
# Check Core Web Vitals in PageSpeed Insights
https://pagespeed.web.dev/?url=https://planpop3d.com
```

### 5. Database query performance
- [ ] Queries return in < 100ms
- [ ] No N+1 queries
- [ ] Indexes on frequently filtered columns
- [ ] RLS doesn't slow down queries significantly

**Test:**
```sql
-- Measure query performance
EXPLAIN ANALYZE
SELECT * FROM projects WHERE user_id = 'test-user';
-- Should use index, return quickly
```

### 6. Performance checklist summary
- [ ] Conversion time < 30 seconds for all file sizes
- [ ] Viewer maintains 60 FPS in all modes
- [ ] Page loads quickly (Lighthouse 90+)
- [ ] No memory leaks
- [ ] Queries efficient
- [ ] Bottlenecks identified and documented

---

## Accuracy audit: Quality matters

### 1. Conversion accuracy
- [ ] Small rooms: walls generated correctly
- [ ] Large rooms: walls generated correctly
- [ ] L-shaped rooms: geometry captured
- [ ] Rooms with jogs: geometry correct
- [ ] Door openings: handled correctly (if supported)
- [ ] Window openings: handled correctly (if supported)

**Test:**
```
1. Create simple rectangular room floor plan (100mm x 100mm)
2. Convert to 3D
3. Measure walls in viewer - should match plan
4. Repeat with L-shaped room
5. Repeat with multi-room plan
```

### 2. Scale detection accuracy
- [ ] Vector PDFs: scale detected with high confidence
- [ ] Raster PDFs: scale detected with medium confidence
- [ ] Poor quality scans: scale detected or prompts for manual
- [ ] Confidence scores reasonable (High/Medium/Low)

**Test:**
```
1. Convert plans of known dimensions
2. Verify scale detected correctly
3. Compare with manual scale measurement
4. Document confidence scores for different plan types
```

### 3. File format support
- [ ] Vector PDFs (from CAD): 100% conversion success
- [ ] Raster PDFs (scanned): 90%+ conversion success
- [ ] PNG/JPEG photos: 80%+ conversion success (lower due to perspective)

**Test:**
```
1. Run test suite against sample floor plans
2. Count successes vs failures
3. Document what causes failures
4. Identify improvements needed
```

### 4. Export quality
- [ ] GLB exports valid (can open in viewers)
- [ ] OBJ exports valid
- [ ] Geometry intact in exported files
- [ ] Scale intact in exported files
- [ ] No missing faces or artifacts

**Test:**
```
1. Generate 3D model
2. Export as GLB
3. Open in Three.js viewer or Babylon.js sandbox
4. Verify geometry matches viewer
5. Repeat for OBJ
```

### 5. Accuracy checklist summary
- [ ] Conversion accuracy > 95% for vector PDFs
- [ ] Scale detection reliable
- [ ] Exports valid and complete
- [ ] Edge cases handled gracefully
- [ ] Error messages helpful

---

## Operations audit: Keep it running

### 1. Monitoring and alerting
- [ ] Error tracking (Sentry) collecting all errors
- [ ] Analytics (PostHog) tracking user actions
- [ ] Performance metrics logged (conversion time, FPS)
- [ ] Alerts configured for critical failures
- [ ] Slack integration for alerts

**Check:**
```bash
# Sentry
# - Are errors being collected?
# - Are error rates normal?
# - Any errors not being tracked?

# PostHog
# - Are events being tracked?
# - Can we see user funnels?
# - Can we identify bottlenecks?
```

### 2. Logging
- [ ] Server logs capture important events
- [ ] Logs include context (user ID, project ID, conversion ID)
- [ ] Sensitive data not logged (API keys, passwords)
- [ ] Log rotation configured (don't fill disk)
- [ ] Log retention policy (how long do we keep logs?)

**Test:**
```bash
# Check logs
tail -100 /var/log/planpop3d/app.log
# Should see: timestamps, severity level, helpful context
# Should NOT see: API keys, passwords, user emails
```

### 3. Backup and recovery
- [ ] Database backups configured
- [ ] Backup frequency: daily (or more for prod)
- [ ] Backup tested (can we actually restore?)
- [ ] Backup retention: 30 days
- [ ] File storage backups: daily

**Test:**
```bash
# Verify recent backup exists
ls -la /backups/database/
# Try restoring to test environment
# Verify data integrity after restore
```

### 4. Health checks
- [ ] API health endpoint: `/api/health`
- [ ] Database connectivity checked
- [ ] Python processor health checked
- [ ] Storage connectivity checked
- [ ] External service availability checked (Stripe, Inngest)

**Test:**
```bash
curl http://localhost:3000/api/health
# Should return 200 with status info
# Example: { "status": "ok", "database": "ok", "processor": "ok" }
```

### 5. Deployment process
- [ ] Deployment automated (CI/CD)
- [ ] Tests run before deployment
- [ ] Migrations run automatically
- [ ] Rollback procedure documented
- [ ] Deployment logs available

**Check:**
```
1. Look at CI/CD pipeline
2. Verify tests run before deploy
3. Verify migrations tracked
4. Verify rollback procedure documented
```

### 6. Capacity planning
- [ ] Database size projected
- [ ] Storage space monitored
- [ ] Server resources monitored (CPU, memory, disk)
- [ ] Growth rate understood (how many users, conversions per day?)
- [ ] Scaling plan in place (what do we do when full?)

**Estimate:**
```
1. Current database size: X GB
2. Daily growth rate: X MB
3. Months until full: X
4. Current storage used: X%
5. Peak load handled: X conversions/hour
```

### 7. Operations checklist summary
- [ ] All systems monitored
- [ ] Alerts configured and working
- [ ] Backups tested
- [ ] Health checks passing
- [ ] Scaling strategy clear

---

## Audit report

After completing all sections, create a report:

```markdown
# PlanPop 3D Audit Report
Date: 2024-02-15
Auditors: [Names]

## Summary
Overall status: [HEALTHY / CAUTION / CRITICAL]

### Key findings
- [Finding 1] - Severity: [Critical/High/Medium/Low]
- [Finding 2] - Severity: [Critical/High/Medium/Low]

## Security
Status: [PASS/NEEDS IMPROVEMENT]
- [✓] or [✗] File upload security
- [✓] or [✗] Auth & authorization
- [✓] or [✗] Database RLS policies
- [✓] or [✗] API security
- [✓] or [✗] Webhook security
- [✓] or [✗] Secrets management

## Performance
Status: [PASS/NEEDS IMPROVEMENT]
- Conversion time: [X seconds avg] (target: < 30s)
- Viewer FPS: [X fps avg] (target: 60 fps)
- Page load: [X ms] (target: < 2500ms)
- Bottleneck: [What's slowest?]

## Accuracy
Status: [PASS/NEEDS IMPROVEMENT]
- Vector PDF conversion: [X%] success
- Raster PDF conversion: [X%] success
- Scale detection accuracy: [X%]
- Export quality: [Good/Acceptable/Poor]

## Operations
Status: [PASS/NEEDS IMPROVEMENT]
- Monitoring: [Complete/Gaps identified]
- Backups: [Tested and working/Untested]
- Health checks: [All passing/Some failing]
- Capacity: [Sufficient/At limit]

## Recommendations (prioritized by impact)
1. [Action] - Impact: [High/Medium/Low] - Timeline: [Immediate/Soon/Eventually]
2. [Action] - Impact: [High/Medium/Low] - Timeline: [Immediate/Soon/Eventually]
3. [Action] - Impact: [High/Medium/Low] - Timeline: [Immediate/Soon/Eventually]

## Next audit
Date: [Planned next audit date]
Focus: [Security/Performance/Accuracy/Full]
```

---

## Quick audit (30 minutes)

If you don't have time for a full audit, do this quick version:

### Security Quick Check
- [ ] Try uploading unsupported file type - is it rejected?
- [ ] Try accessing other user's project - is it denied?
- [ ] Check env vars for exposed secrets
- [ ] Verify HTTPS in production

### Performance Quick Check
- [ ] Upload sample floor plan - does it convert in < 30 seconds?
- [ ] View 3D model - is FPS smooth?
- [ ] Run Lighthouse - is score 80+?
- [ ] Check Sentry - any error spikes?

### Accuracy Quick Check
- [ ] Convert vector PDF - is 3D correct?
- [ ] Convert raster PDF - is 3D correct?
- [ ] Download GLB - does it open in viewer?

### Operations Quick Check
- [ ] Check health endpoint - is it 200?
- [ ] Check recent logs - any errors?
- [ ] Check database backup - is it recent?
- [ ] Check Sentry alerts - are they working?

If anything fails, escalate to full audit.
