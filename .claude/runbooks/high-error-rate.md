# High Error Rate - PlanPop 3D

**Severity:** P2 - Elevated errors, some users affected but service partially available

When error rates spike above normal baseline (>5% of requests failing).

## Quick diagnosis (< 2 minutes)

```bash
# 1. Check error rate in logs
railway logs --service api | grep -c "ERROR\|error" | awk '{print "Last 1000 lines: " $1 " errors"}'

# 2. Check error rate in Sentry
# https://sentry.io/projects/planpop-3d/
# Dashboard shows real-time error rate

# 3. Check processor errors
railway logs --service processor | grep -i "exception\|error\|traceback"

# 4. Check specific error spikes by endpoint
# Sentry → Issues → Filter by recent

# 5. Get error rate percentage
# (failed requests) / (total requests) * 100
# Should be <0.5% normally, spike >5% requires investigation
```

## Scenario 1: Conversion failures spike

Many upload-to-3D conversions are failing. Users see "Conversion failed - try again" errors.

### Diagnosis

```sql
-- Find recent failed conversions
SELECT id, user_id, status, error_message, created_at
FROM projects
WHERE status = 'failed'
AND created_at > NOW() - INTERVAL '30 minutes'
ORDER BY created_at DESC
LIMIT 20;

-- Count failure rate
WITH recent AS (
  SELECT status FROM projects
  WHERE created_at > NOW() - INTERVAL '30 minutes'
)
SELECT status, COUNT(*) as count,
  ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) as percentage
FROM recent
GROUP BY status;

-- Common error messages
SELECT error_message, COUNT(*) as count
FROM projects
WHERE status = 'failed'
AND created_at > NOW() - INTERVAL '1 hour'
GROUP BY error_message
ORDER BY count DESC;
```

### Root causes

```bash
# 1. Processor crashes (high CPU/memory)
railway logs --service processor | grep -E "OOM|MemoryError|timeout"

# 2. PDF parsing failures (unsupported format)
railway logs --service processor | grep -E "pymupdf|parse|exception"

# 3. Geometry detection failures (bad floor plans)
railway logs --service processor | grep -i "geometry\|wall.*detection"

# 4. Mesh generation failures (malformed walls)
railway logs --service processor | grep -i "mesh\|trimesh"

# 5. Inngest job failures (retries exhausted)
# Check https://app.inngest.com → floor-plan-conversion → Failed
```

### Fix conversion failures

**Option 1: Check processor resources**

```bash
# Is processor running out of memory?
railway logs --service processor | tail -50 | grep -i "memory\|rss\|heap"

# Check current CPU/memory usage
railway metrics --service processor

# If OOM, increase instance size
railway variables set PROCESSOR_MEMORY=2Gi # Increase to 2GB
railway redeploy --service processor
```

**Option 2: Check for unsupported file format**

```bash
# Sample errors
"pymupdf error: document is password protected"
"opencv: image format not supported"

# For PDF issues
# - Check file size (>20MB may fail)
# - Check if scanned vs vector PDF
# - Check resolution

# Notify user: "This floor plan format is not supported. Try a cleaner PDF."
```

**Option 3: Check geometry detection**

```bash
# Common error pattern
"geometry detection confidence: 0.3 (threshold: 0.7)"
"Unable to extract wall corners"
"No valid walls detected"

# This is expected for some floor plans
# User should provide clearer plan or manually set scale
# Add UI: "We couldn't automatically detect walls. Please provide a scale reference."

# Log metric for analysis
railway logs --service processor | grep "detection confidence" | awk '{print $NF}' | \
  awk '{sum+=$1; count++} END {print "Avg confidence: " sum/count}'
```

**Option 4: Mass retry failed conversions**

```bash
# If it was a temporary issue (e.g., processor was restarted)
# Retry all failed projects from last 1 hour

INSERT INTO inngest_events (name, data, created_at)
SELECT
  'floor-plan.convert' as name,
  jsonb_build_object(
    'project_id', id,
    'user_id', user_id,
    'floor_plan_path', floor_plan_path
  ) as data,
  NOW() as created_at
FROM projects
WHERE status = 'failed'
AND error_message != 'File format not supported'  -- Don't retry obviously bad files
AND created_at > NOW() - INTERVAL '1 hour'
LIMIT 100;  -- Limit batch size

-- Reset projects to pending so UI shows "processing"
UPDATE projects
SET status = 'processing', error_message = NULL
WHERE status = 'failed'
AND created_at > NOW() - INTERVAL '1 hour'
LIMIT 100;
```

### Verification

```bash
# Monitor conversion queue
while true; do
  echo "=== $(date) ==="

  # Count by status
  psql -c "
    SELECT status, COUNT(*) FROM projects
    WHERE created_at > NOW() - INTERVAL '1 hour'
    GROUP BY status;
  "

  # Check processor logs
  echo "Recent processor errors:"
  railway logs --service processor -f | grep -i "error" | head -3

  sleep 30
done
```

---

## Scenario 2: Upload validation failures spike

Files are being rejected at upload time. "File validation failed" errors.

### Diagnosis

```bash
# Check upload validation errors
railway logs --service api | grep -E "upload|validation" | grep -i "error\|failed"

# Count validation failures
select count(*) from uploads where status = 'rejected'
  and created_at > now() - interval '1 hour';

# What validations are failing?
SELECT error_reason, COUNT(*) as count
FROM uploads
WHERE status = 'rejected'
AND created_at > NOW() - INTERVAL '1 hour'
GROUP BY error_reason
ORDER BY count DESC;
```

### Common validation failures

```
- "File too large (25MB > 20MB)"
- "Unsupported file type (application/msword)"
- "MIME type mismatch: declared PDF but contains image"
- "File appears to be corrupted"
```

### Fix validation errors

**Option 1: Adjust size limit** (if legitimate files being rejected)

```typescript
// lib/validation/floor-plan.ts
// If most files are 15-25MB, increase limit slightly
const MAX_FILE_SIZE = 30 * 1024 * 1024; // Increase from 20 to 30MB
```

**Option 2: Support additional file types**

```typescript
// If users uploading .tiff, .bmp, etc.
const ALLOWED_TYPES = [
  'application/pdf',
  'image/png',
  'image/jpeg',
  'image/webp',
  'image/tiff',  // Add TIFF support
];

// Update processor to handle new types
# services/processor/main.py
if file_type == 'tiff':
  image = cv2.imread(file_path)
  # Process as raster
```

**Option 3: Better error messages**

```typescript
// apps/web/components/upload/upload-error.tsx
const errorMessages = {
  'file_too_large': 'File is too large. Max 20MB for floor plans.',
  'invalid_type': 'File type not supported. Please upload a PDF, PNG, or JPEG.',
  'corrupted_file': 'File appears damaged. Try re-exporting from your software.',
  'mime_mismatch': 'File name doesn\'t match content. Save as correct format.',
};
```

**Option 4: Bypass validation** (risky - last resort)

```sql
-- If validation is broken but files are actually OK
-- (only if you've verified the issue is false-positive)

UPDATE uploads
SET status = 'approved',
    validation_skipped = true,
    validation_skipped_reason = 'False positive in magic byte check'
WHERE status = 'rejected'
AND created_at > NOW() - INTERVAL '30 minutes'
AND error_reason = 'MIME type mismatch'
LIMIT 50;
```

### Verification

```bash
# Test upload with various files
for file in test.pdf test.png test.jpg; do
  echo "Testing: $file"
  curl -X POST https://planpop3d.vercel.app/api/upload \
    -H "Authorization: Bearer $TOKEN" \
    -F "file=@$file" \
    -F "projectId=test-123"
done
```

---

## Scenario 3: 3D Viewer crashes

The browser 3D viewer component is crashing. Users see white screen or "Viewer error" message.

### Diagnosis

```bash
# Check browser console errors
# Sentry → JavaScript Errors → Filter by viewer

# Common viewer errors
- "Cannot read property 'geometry' of undefined"  (malformed GLB)
- "WebGL context lost"  (GPU memory issue)
- "Failed to load model: 404"  (output file not found)
- "Out of memory"  (large model, browser limit)

# Check error rate by browser version
# Sentry → Issues → Browser breakdown
```

### Root causes

```bash
# 1. GLB file is corrupted/incomplete
# 2. Model too large (>200MB GLB)
# 3. Browser doesn't support WebGL
# 4. Download URL expired (>10 minutes)
# 5. User's GPU doesn't support the shaders
```

### Fix viewer crashes

**Option 1: Validate GLB files**

```bash
# Check if generated GLB is valid
npm run scripts:validate-glb -- <glb_file_path>

# If broken GLBs in output:
# 1. Check processor logs for incomplete generation
# 2. Regenerate from floor plan
# 3. Or re-export

python -c "
import trimesh
try:
    mesh = trimesh.load('model.glb')
    print(f'Valid. Vertices: {len(mesh.vertices)}, Faces: {len(mesh.faces)}')
except Exception as e:
    print(f'Invalid: {e}')
"
```

**Option 2: Implement model size limit**

```typescript
// Prevent loading of extremely large models
async function loadModel(glbUrl: string) {
  // Check Content-Length header
  const response = await fetch(glbUrl, { method: 'HEAD' });
  const fileSize = parseInt(response.headers.get('content-length') || '0', 10);

  if (fileSize > 200 * 1024 * 1024) { // 200MB limit
    return {
      error: 'Model too large to load in browser. Download file instead.',
      fileSize,
    };
  }

  // Load and render
  return gltfLoader.load(glbUrl);
}
```

**Option 3: Add fallback viewer**

```typescript
// If Three.js viewer fails, show basic fallback
export function ViewerWithFallback({ modelUrl }: { modelUrl: string }) {
  const [useFallback, setUseFallback] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (useFallback || error) {
    return (
      <ModelViewerFallback
        modelUrl={modelUrl}
        onError={() => setError('Failed to load 3D model')}
      />
    );
  }

  return (
    <ErrorBoundary
      fallback={<div>Viewer error. Try downloading the file instead.</div>}
      onError={() => setError('Viewer crashed')}
    >
      <ThreeJsViewer modelUrl={modelUrl} />
    </ErrorBoundary>
  );
}
```

**Option 4: Check browser compatibility**

```typescript
// Detect and warn about unsupported browsers
function checkWebGLSupport() {
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl') || canvas.getContext('webgl2');
    return !!gl;
  } catch (e) {
    return false;
  }
}

if (!checkWebGLSupport()) {
  return <Alert>Your browser doesn't support 3D viewing. Download the file instead.</Alert>;
}
```

### Verification

```bash
# Test viewer with various model sizes
# 1. Small model (1MB) - should load instantly
# 2. Medium model (50MB) - should load in <5s
# 3. Large model (>200MB) - should show error

# Check error logs
# Sentry → Issues → viewer-crash
# Should decrease after fix
```

---

## Scenario 4: API timeout errors

Requests are timing out. "504 Gateway Timeout" or "Request Timeout" errors.

### Diagnosis

```bash
# Check response times
railway logs --service api | grep -oP 'duration: \K[0-9]+' | awk '{sum+=$1; count++} END {print "Avg: " sum/count "ms"}'

# Find slow endpoints
railway logs --service api | grep "duration:" | sort -t: -k2 -rn | head -10

# Check if database queries are slow
# Sentry → Performance → Slow transactions
# Filter by endpoint
```

### Common causes

- **Slow floor plan processing**: `POST /api/convert` takes 30+ seconds
- **Large file uploads**: `POST /api/upload` times out on 20MB files
- **Slow database queries**: `GET /api/projects/[id]` doing N+1 queries
- **Processor unavailable**: Requests to processor timeout

### Fix timeout errors

**Option 1: Increase timeout limits**

```typescript
// apps/web/app/api/convert/route.ts
export async function POST(req: NextRequest) {
  // Default Next.js timeout: 30 seconds
  // Need to increase for 3D processing

  // Deploy to production with timeout: 120 (can set in vercel.json)
  // For local testing:
  req.socket.setTimeout(120000); // 2 minutes
}

// vercel.json
{
  "functions": {
    "app/api/convert/route.ts": {
      "maxDuration": 120
    }
  }
}
```

**Option 2: Optimize slow endpoints**

```typescript
// Example: Optimize project detail query
// SLOW: Loads all conversions + all credits + all files
const project = await db
  .select()
  .from(projects)
  .leftJoin(conversions, eq(projects.id, conversions.projectId))
  .leftJoin(credits, eq(projects.userId, credits.userId))
  .where(eq(projects.id, projectId));

// FAST: Select only necessary fields
const project = await db
  .select({
    id: projects.id,
    name: projects.name,
    status: projects.status,
    outputGlb: projects.outputGlbPath,
  })
  .from(projects)
  .where(eq(projects.id, projectId))
  .limit(1);
```

**Option 3: Implement request queuing**

```typescript
// If conversion endpoint is getting hammered, queue requests
const conversionQueue = new PQueue({
  concurrency: 2, // Only 2 simultaneous conversions
  interval: 1000,
  intervalCap: 5, // Max 5 per second
});

export async function POST(req: NextRequest) {
  return conversionQueue.add(async () => {
    // Actual conversion logic
  });
}
```

**Option 4: Add streaming response** (for upload)

```typescript
// Instead of waiting for full processing, return immediately
export async function POST(req: NextRequest) {
  const projectId = await uploadFile(req);

  // Don't wait for conversion to complete
  // Just queue it and return
  inngest.send({
    name: 'floor-plan.convert',
    data: { projectId },
  });

  return NextResponse.json(
    { projectId, status: 'processing' },
    { status: 202 } // Accepted
  );
}
```

### Verification

```bash
# Monitor response times after fix
while true; do
  time curl -X POST https://planpop3d.vercel.app/api/convert \
    -H "Authorization: Bearer $TOKEN" \
    -d '{"projectId": "test-123"}'
  sleep 30
done
```

---

## Scenario 5: Memory leak / resource exhaustion

Error rate stays elevated. Memory usage climbing. Services getting slower.

### Diagnosis

```bash
# Check memory usage
railway logs --service api | grep -i "memory\|heap\|gc"

# Check for memory leaks over time
# Sentry → Performance → Profiling
# Monitor heap size trend

# Check for open connections not being closed
railway logs --service api | grep -i "connection" | tail -20

# Check file handles
lsof -p <PROCESS_ID> | wc -l
```

### Common memory leak causes

- Files not being garbage collected
- Event listeners not cleaned up
- Database connections not closed
- Large objects stored in cache

### Fix memory issues

**Option 1: Restart service** (short-term)

```bash
# Restart will free memory
railway redeploy --service api

# Or scale to new instance
railway scale --service api --count 2
```

**Option 2: Find and fix leak**

```typescript
// Example: File handle leak
// LEAKY:
fs.readFile(path, data => process.stdout.write(data));

// FIXED:
const stream = fs.createReadStream(path);
stream.pipe(process.stdout);
stream.on('close', () => console.log('Stream closed'));
```

**Option 3: Implement heap dump and analysis**

```bash
# Capture heap dump
node --inspect=0.0.0.0:9229 app.js

# In Chrome DevTools
# chrome://inspect → Click "Inspect" → Memory tab → Take heap snapshot

# Compare snapshots to find growing objects
```

---

## Systematic error response

### When error rate spikes

1. **Alert threshold** (if not already alerted):
   - >5% error rate = P2 alert
   - >10% error rate = P1 alert + escalate

2. **Identify affected endpoint**:
   ```
   Sentry → Issues → Group by endpoint
   Which route has the most errors?
   ```

3. **Check for recent deployment**:
   ```bash
   vercel deployments list
   railway deployments
   # Did anything deploy in last 30 min?
   ```

4. **Rollback if recent deployment**:
   ```bash
   # Rollback to previous version
   railway rollback --service api
   vercel promote <PREVIOUS_DEPLOYMENT_ID>
   ```

5. **If no recent changes**: Follow specific scenario above

### Monitoring & alerting

Configure alerts for:
- Error rate > 5% (P2)
- Error rate > 10% (P1)
- Specific error spike (e.g., 100+ conversion failures in 5 min)
- 50xx errors > 10% of requests
- API endpoint p99 latency > 30 seconds

---

## Post-incident

### Checklist

- [ ] Root cause identified
- [ ] Error rate back to <0.5%
- [ ] Fix deployed to production
- [ ] Monitoring alerts working
- [ ] Runbook updated with new scenario (if novel)

### Ticket template

```markdown
## Error Spike: [Date] [Time]

**Duration:** 10 min
**Severity:** P2
**Error rate:** 8.5% (normal: 0.3%)
**Users affected:** ~50

### Root cause
[What caused the spike]

### Resolution
[How we fixed it]

### Prevention
- [ ] [Action to prevent recurrence]
- [ ] [Monitoring improvement]
- [ ] [Documentation update]
```

